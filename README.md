# AssistenteAI Studio — Atendimento Inteligente & CRM Automático

Sistema completo de automação de atendimento ao cliente com Inteligência Artificial, extração estruturada de leads em tempo real e painel de gestão integrado ao WhatsApp.

## Funcionalidades Principais
- **Atendimento Contextual (RAG Dinâmico):** Upload instantâneo de catálogos e regras de negócio em `.PDF`, `.CSV`, `.TXT` ou `.JSON` diretamente pela interface web.
- **CRM Automático sem Duplicação:** Identifica e atualiza progressivamente os dados do cliente (Nome, Telefone, Produto/Imóvel de interesse, Data/Hora de agendamento) numa única ficha no banco de dados.
- **Integração Direta com WhatsApp:** Botão de seguimento rápido que abre o WhatsApp Desktop/Web já com o número sanitizado e mensagem personalizada.
- **Arquitetura Modular:** Backend assíncrono em Python (FastAPI + SQLite) e Frontend leve em HTML5, CSS3 e JavaScript puro.

## Tecnologias Utilizadas
- **Backend:** Python, FastAPI, Uvicorn, SQLite3, PyPDF
- **Inteligência Artificial:** Groq Cloud API (`openai/gpt-oss-120b`) com *Structured JSON Outputs*
- **Frontend:** HTML5, CSS3, Vanilla JavaScript

## Como Executar Localmente
1. Clone o repositório e entre na pasta do projeto:
   ```bash
   git clone https://github.com
   cd assistente-ai-crm
   ```
2. Crie e ative o ambiente virtual:
   ```bash
   python -m venv venv
   venv\Scripts\activate  # Windows
   ```
3. Instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```
4. Crie um ficheiro `.env` na raiz com a sua chave gratuita da Groq:
   ```env
   GROQ_API_KEY=gsk_sua_chave_aqui
   ```
5. Inicie o servidor:
   ```bash
   uvicorn main:app --reload
   ```
   Acesse `http://127.0.0.1:8000` no navegador.
