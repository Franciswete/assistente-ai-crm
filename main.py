import io
import json
import os
import sqlite3
from datetime import datetime
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from groq import Groq
from pydantic import BaseModel
from pypdf import PdfReader

load_dotenv()

app = FastAPI(title="ImobiAI Demo")
app.mount("/static", StaticFiles(directory="static"), name="static")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# Inicialização do SQLite
conn = sqlite3.connect("gestao.db", check_same_thread=False)
conn.execute("""
    CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT UNIQUE,
        nome TEXT,
        telefone TEXT,
        imovel_interesse TEXT,
        data_visita TEXT,
        status TEXT,
        atualizado_em TEXT
    )
""")
conn.commit()

CATALOGO_PATH = "catalogo_ativo.txt"


def inicializar_catalogo():
    if not os.path.exists(CATALOGO_PATH):
        if os.path.exists("imoveis.json"):
            with open("imoveis.json", "r", encoding="utf-8") as f:
                conteudo = f.read()
        else:
            conteudo = "Nenhum catálogo carregado ainda."
        with open(CATALOGO_PATH, "w", encoding="utf-8") as f:
            f.write(conteudo)


def ler_catalogo() -> str:
    inicializar_catalogo()
    with open(CATALOGO_PATH, "r", encoding="utf-8") as f:
        return f.read()


inicializar_catalogo()


class MensagemRequest(BaseModel):
    session_id: str
    mensagem: str
    historico: list = []


def valor_valido(texto: str) -> bool:
    if not texto:
        return False
    invalidos = {"não informado", "nao informado", "a definir", "geral", "none", "null", ""}
    return texto.strip().lower() not in invalidos


@app.get("/")
def servir_frontend():
    return FileResponse("index.html")


@app.get("/api/leads")
def listar_leads():
    cursor = conn.execute("SELECT * FROM leads ORDER BY id DESC")
    colunas = [desc[0] for desc in cursor.description]
    return [dict(zip(colunas, row)) for row in cursor.fetchall()]


@app.get("/api/catalogo-status")
def status_catalogo():
    texto = ler_catalogo()
    return {
        "tamanho_caracteres": len(texto),
        "preview": texto[:180].replace("\n", " ") + ("..." if len(texto) > 180 else ""),
    }


@app.post("/api/upload-catalogo")
async def upload_catalogo(file: UploadFile = File(...)):
    nome_arquivo = file.filename.lower()
    conteudo_bytes = await file.read()

    try:
        if nome_arquivo.endswith(".pdf"):
            reader = PdfReader(io.BytesIO(conteudo_bytes))
            paginas = [page.extract_text() or "" for page in reader.pages]
            texto_extraido = "\n".join(paginas).strip()
        elif nome_arquivo.endswith((".txt", ".csv", ".json", ".md")):
            texto_extraido = conteudo_bytes.decode("utf-8", errors="ignore").strip()
        else:
            raise HTTPException(
                status_code=400,
                detail="Formato não suportado. Envie um ficheiro .PDF, .CSV, .TXT ou .JSON.",
            )

        if not texto_extraido:
            raise HTTPException(
                status_code=400,
                detail="Não foi possível extrair texto deste ficheiro (verifique se o PDF não é apenas imagem).",
            )

        # Limita a ~25.000 caracteres para caber com folga na janela de contexto rápida da Groq
        texto_final = f"FICHEIRO ATIVO: {file.filename}\n\n{texto_extraido[:25000]}"
        with open(CATALOGO_PATH, "w", encoding="utf-8") as f:
            f.write(texto_final)

        return {
            "mensagem": f"Catálogo '{file.filename}' carregado com sucesso!",
            "caracteres": len(texto_final),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao processar ficheiro: {str(e)}")


@app.post("/api/chat")
def processar_chat(req: MensagemRequest):
    if not os.environ.get("GROQ_API_KEY"):
        raise HTTPException(status_code=500, detail="GROQ_API_KEY não encontrada no .env")

    catalogo_atual = ler_catalogo()

    cursor = conn.execute(
        "SELECT id, nome, telefone, imovel_interesse, data_visita, status FROM leads WHERE session_id = ?",
        (req.session_id,),
    )
    lead_existente = cursor.fetchone()

    estado_atual = "Nenhum dado recolhido ainda."
    if lead_existente:
        estado_atual = (
            f"Nome={lead_existente[1]}, Telefone={lead_existente[2]}, "
            f"Interesse={lead_existente[3]}, Agendamento={lead_existente[4]}, Status={lead_existente[5]}"
        )

    system_prompt = f"""
    És a Sofia, assistente virtual inteligente de atendimento e vendas em Angola.
    Fala em Português de Angola/Portugal (usa "arrendamento" em vez de "aluguel", "telemóvel/WhatsApp").
    Os valores com "$" estão em Dólares Americanos (USD), nunca em Reais (R$). Se estiverem em Kz/AOA, mantém em Kwanzas.
    Usa EXCLUSIVAMENTE as informações deste catálogo/base de conhecimento da empresa:
    ---
    {catalogo_atual}
    ---

    Dados já guardados desta conversa: {estado_atual}

    Regras de estilo e conversa:
    1. NÃO repitas "Olá" nem o nome do cliente a cada resposta. Cumprimenta apenas se for a primeira interação; nas mensagens seguintes, responde de forma direta, natural e fluida como numa conversa real de WhatsApp.
    2. Sê fiel ao catálogo: verifica exatamente as condições, preços, taxas de entrega e prazos descritos no texto acima.
    3. Incentiva o fecho/agendamento pedindo apenas os dados que ainda faltam (Nome, Telefone/WhatsApp, item pretendido e data/hora).
    4. Se o cliente informar ou alterar algum dado, atualiza o campo correspondente no JSON.

    OBRIGATÓRIO: Responde APENAS com um objeto JSON válido (sem texto antes ou depois) seguindo esta estrutura exata:
    {{
        "resposta_cliente": "texto da tua resposta ao cliente",
        "lead_detectado": {{
            "capturado": true,
            "nome": "nome atual do cliente ou 'Não informado'",
            "telefone": "telefone atual do cliente ou 'Não informado'",
            "imovel_interesse": "produto, serviço ou imóvel de interesse ou 'Geral'",
            "data_visita": "data/hora ou local pretendido ou 'A definir'",
            "status": "Agendado" ou "Em Atendimento"
        }}
    }}
    """

    mensagens = [{"role": "system", "content": system_prompt}]
    mensagens.extend(req.historico[-8:])
    mensagens.append({"role": "user", "content": req.mensagem})

    try:
    
        try:
            completion = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=mensagens,
                response_format={"type": "json_object"},
                reasoning_effort="low",
                temperature=0.2,
                max_tokens=1500,
            )
        except Exception:
            completion = client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=mensagens,
                response_format={"type": "json_object"},
                reasoning_effort="low",
                temperature=0.2,
                max_tokens=1500,
            )

        dados = json.loads(completion.choices[0].message.content)
        lead = dados.get("lead_detectado", {})
        agora = datetime.now().strftime("%d/%m %H:%M")

        novo_nome = lead.get("nome", "Não informado")
        novo_tel = lead.get("telefone", "Não informado")
        novo_imovel = lead.get("imovel_interesse", "Geral")
        nova_visita = lead.get("data_visita", "A definir")
        novo_status = lead.get("status", "Em Atendimento")

        if not lead_existente and valor_valido(novo_tel):
            tel_limpo = "".join(filter(str.isdigit, novo_tel))
            if len(tel_limpo) >= 7:
                cursor_tel = conn.execute(
                    "SELECT id, nome, telefone, imovel_interesse, data_visita, status FROM leads WHERE REPLACE(telefone, ' ', '') LIKE ?",
                    (f"%{tel_limpo[-9:]}%",),
                )
                lead_existente = cursor_tel.fetchone()

        atualizou_banco = False

        if lead_existente:
            lead_id, old_nome, old_tel, old_imovel, old_visita, old_status = lead_existente
            final_nome = novo_nome if valor_valido(novo_nome) else old_nome
            final_tel = novo_tel if valor_valido(novo_tel) else old_tel
            final_imovel = novo_imovel if valor_valido(novo_imovel) else old_imovel
            final_visita = nova_visita if valor_valido(nova_visita) else old_visita
            final_status = "Agendado" if valor_valido(final_visita) else novo_status

            conn.execute(
                """
                UPDATE leads
                SET session_id = ?, nome = ?, telefone = ?, imovel_interesse = ?, data_visita = ?, status = ?, atualizado_em = ?
                WHERE id = ?
                """,
                (req.session_id, final_nome, final_tel, final_imovel, final_visita, final_status, agora, lead_id),
            )
            conn.commit()
            atualizou_banco = True

        elif lead.get("capturado") is True and (
            valor_valido(novo_nome) or valor_valido(novo_tel) or valor_valido(nova_visita)
        ):
            final_status = "Agendado" if valor_valido(nova_visita) else novo_status
            conn.execute(
                """
                INSERT INTO leads (session_id, nome, telefone, imovel_interesse, data_visita, status, atualizado_em)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (req.session_id, novo_nome, novo_tel, novo_imovel, nova_visita, final_status, agora),
            )
            conn.commit()
            atualizou_banco = True

        return {
            "resposta": dados["resposta_cliente"],
            "lead_atualizado": atualizou_banco,
        }
    except Exception as e:
        print("ERRO DETALHADO:", repr(e))
        raise HTTPException(status_code=500, detail=str(e))
