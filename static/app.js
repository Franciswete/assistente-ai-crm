let sessionId = 'sess_' + Date.now();
let historico = [];

const chatBox = document.getElementById('chat-box');
const form = document.getElementById('chat-form');
const input = document.getElementById('msg-input');
const btn = document.getElementById('send-btn');
const uploadBtn = document.getElementById('upload-btn');
const novaConversaBtn = document.getElementById('nova-conversa-btn');
const atualizarLeadsBtn = document.getElementById('atualizar-leads-btn');

function mostrarNotificacao(mensagem, isErro = false) {
    const toast = document.getElementById('toast-notificacao');
    const icone = document.getElementById('toast-icone');
    const texto = document.getElementById('toast-texto');

    toast.className = isErro ? 'toast erro' : 'toast';
    icone.textContent = isErro ? '✖' : '✔';
    texto.textContent = mensagem;
    toast.style.display = 'flex';

    setTimeout(() => {
        toast.style.display = 'none';
    }, 4500);
}

function iniciarBoasVindas() {
    chatBox.innerHTML = '<div class="msg-bot">Olá! Sou a Sofia, assistente virtual. Como posso ajudar hoje?</div>';
}

function novaConversa() {
    sessionId = 'sess_' + Date.now();
    historico = [];
    iniciarBoasVindas();
}

function addMsg(texto, classe) {
    const div = document.createElement('div');
    div.className = classe;
    div.textContent = texto;
    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
}

async function atualizarStatusCatalogo() {
    try {
        const res = await fetch('/api/catalogo-status');
        const data = await res.json();
        const match = data.preview.match(/FICHEIRO ATIVO:\s*([^\s]+)/);
        const nomeFicheiro = match ? match[1] : 'Catálogo Padrão';
        document.getElementById('catalogo-info').innerHTML =
            '📄 <strong>Base Ativa:</strong> ' + nomeFicheiro + ' (' + data.tamanho_caracteres + ' caracteres)';
    } catch (e) {
        console.error('Erro ao buscar status do catálogo:', e);
    }
}

async function enviarCatalogo() {
    const fileInput = document.getElementById('catalogo-file');
    if (!fileInput.files || !fileInput.files.length) {
        mostrarNotificacao('Selecione primeiro um ficheiro .PDF, .CSV ou .TXT.', true);
        return;
    }

    const nomeArquivo = fileInput.files[0].name;
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);

    uploadBtn.disabled = true;
    uploadBtn.textContent = '⏳ A treinar IA...';

    try {
        const res = await fetch('/api/upload-catalogo', {
            method: 'POST',
            body: formData
        });
        const data = await res.json();

        if (!res.ok) {
            mostrarNotificacao(data.detail || 'Falha no upload', true);
        } else {
            fileInput.value = '';
            novaConversa();
            await atualizarStatusCatalogo();
            mostrarNotificacao('Treino concluído! A IA já conhece o ficheiro "' + nomeArquivo + '".');
            addMsg('✅ Base de conhecimento atualizada com "' + nomeArquivo + '". Já pode fazer perguntas sobre este catálogo!', 'msg-bot');
        }
    } catch (err) {
        mostrarNotificacao('Erro ao ligar ao servidor FastAPI.', true);
    } finally {
        uploadBtn.disabled = false;
        uploadBtn.textContent = 'Treinar IA (Upload)';
    }
}

function gerarLinkWhatsApp(lead) {
    let nums = (lead.telefone || '').replace(/\D/g, '');
    if (nums.length < 7) {
        return '<span style="color:#64748b;font-size:12px;">Sem número</span>';
    }

    if (nums.startsWith('0')) {
        nums = nums.substring(1);
    }

    const numeroCompleto = nums.length === 9 ? '244' + nums : nums;
    const saudacao = lead.nome && lead.nome !== 'Não informado' ? 'Olá ' + lead.nome + ',' : 'Olá,';
    const textoMsg = saudacao + ' damos seguimento ao seu atendimento sobre ' + lead.imovel_interesse + '.';

    const params = new URLSearchParams({
        phone: numeroCompleto,
        text: textoMsg
    });
    const url = 'whatsapp://send?' + params.toString();

    return '<div style="display:flex; gap:6px; align-items:center;">' +
           '<a class="btn-wa" href="' + url + '">WhatsApp</a>' +
           '<button type="button" class="btn-sec" onclick="copiarContato(\'' + numeroCompleto + '\', \'' + textoMsg.replace(/'/g, "\\'") + '\')">Copiar</button>' +
           '</div>';
}

function copiarContato(numero, msg) {
    navigator.clipboard.writeText('+' + numero + ' - ' + msg);
    mostrarNotificacao('Número e mensagem copiados!');
}

async function carregarLeads() {
    try {
        const res = await fetch('/api/leads');
        const leads = await res.json();
        const tbody = document.getElementById('leads-table');
        tbody.innerHTML = leads.map(l =>
            '<tr>' +
                '<td><strong>' + l.nome + '</strong></td>' +
                '<td>' + l.telefone + '</td>' +
                '<td>' + l.imovel_interesse + '</td>' +
                '<td style="color:#6ee7b7">' + l.data_visita + '</td>' +
                '<td><span class="status-pill">' + l.status + '</span></td>' +
                '<td>' + gerarLinkWhatsApp(l) + '</td>' +
            '</tr>'
        ).join('');
    } catch (err) {
        console.error('Erro ao carregar leads:', err);
    }
}

uploadBtn.addEventListener('click', enviarCatalogo);
novaConversaBtn.addEventListener('click', novaConversa);
atualizarLeadsBtn.addEventListener('click', carregarLeads);

form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const texto = input.value.trim();
    if (!texto) return;
    addMsg(texto, 'msg-user');
    input.value = '';
    btn.disabled = true;

    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: sessionId, mensagem: texto, historico: historico })
        });
        const data = await res.json();
        if (!res.ok) {
            addMsg('Erro: ' + (data.detail || 'Verifique o terminal'), 'msg-erro');
        } else {
            addMsg(data.resposta, 'msg-bot');
            historico.push({ role: 'user', content: texto }, { role: 'assistant', content: data.resposta });
            if (data.lead_atualizado) carregarLeads();
        }
    } catch (err) {
        addMsg('Falha de ligação ao servidor FastAPI.', 'msg-erro');
    } finally {
        btn.disabled = false;
    }
});

iniciarBoasVindas();
atualizarStatusCatalogo();
carregarLeads();
