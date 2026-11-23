const $ = (id) => document.getElementById(id);
const nomeInput = $("lider-nome");
const cpfInput = $("lider-cpf");
const etapaId = $("etapa-id");
const etapaLista = $("etapa-lista");
const formAval = $("form-aval");
const listaLiderados = $("lista-liderados");

let credenciais = null; // {nome, cpf}
let liderados = [];
let atual = null;

function mostrar(el, texto) {
  el.textContent = texto;
  el.hidden = false;
}

function formatarCpf(valor) {
  const d = valor.replace(/\D/g, "").slice(0, 11);
  let f = d.slice(0, 3);
  if (d.length > 3) f += "." + d.slice(3, 6);
  if (d.length > 6) f += "." + d.slice(6, 9);
  if (d.length > 9) f += "-" + d.slice(9, 11);
  return f;
}
cpfInput.addEventListener("input", () => {
  cpfInput.value = formatarCpf(cpfInput.value);
});

function conceito(nota) {
  for (const [min, max, rotulo] of window.ESCALA) {
    if (nota >= min && nota <= max) return rotulo;
  }
  return "";
}

async function post(url, corpo) {
  const resp = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(corpo),
  });
  let data = {};
  try {
    data = await resp.json();
  } catch (e) {}
  return { ok: resp.ok, data };
}

async function carregarLiderados() {
  const { ok, data } = await post("/api/avaliacao/liderados", credenciais);
  if (!ok) return { ok, erro: data.erro || "Não foi possível verificar seus dados." };
  liderados = data.liderados;
  return { ok: true };
}

function desenharLista() {
  const feitas = liderados.filter((l) => l.avaliado).length;
  $("progresso").textContent = `${feitas} de ${liderados.length} liderados avaliados.`;
  listaLiderados.innerHTML = "";
  if (liderados.length === 0) {
    listaLiderados.textContent = "Nenhum liderado cadastrado para você.";
    return;
  }
  for (const l of liderados) {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "liderado" + (l.avaliado ? " feito" : "");
    const nome = document.createElement("span");
    nome.textContent = l.nome;
    const setor = document.createElement("small");
    setor.textContent = l.setor;
    const status = document.createElement("em");
    status.textContent = l.avaliado ? "✔ Avaliado" : "Avaliar";
    const info = document.createElement("div");
    info.append(nome, setor);
    item.append(info, status);
    item.disabled = l.avaliado;
    item.addEventListener("click", () => abrirAvaliacao(l));
    listaLiderados.appendChild(item);
  }
}

$("btn-entrar").addEventListener("click", async () => {
  $("msg-id").hidden = true;
  const nome = nomeInput.value.trim();
  const cpf = cpfInput.value.replace(/\D/g, "");
  if (!nome || cpf.length !== 11) {
    mostrar($("msg-id"), "Informe seu nome completo e CPF.");
    return;
  }
  credenciais = { nome, cpf };
  const r = await carregarLiderados();
  if (!r.ok) {
    credenciais = null;
    mostrar($("msg-id"), r.erro);
    return;
  }
  etapaId.hidden = true;
  etapaLista.hidden = false;
  desenharLista();
});

function abrirAvaliacao(l) {
  atual = l;
  formAval.reset();
  document.querySelectorAll(".conceito").forEach((p) => (p.textContent = ""));
  $("msg-aval").hidden = true;
  $("aval-titulo").textContent = `${l.nome} — ${l.setor}`;
  etapaLista.hidden = true;
  formAval.hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

$("btn-voltar").addEventListener("click", () => {
  formAval.hidden = true;
  etapaLista.hidden = false;
  desenharLista();
});

formAval.addEventListener("change", (ev) => {
  const radio = ev.target;
  if (radio.type !== "radio") return;
  const i = radio.name.slice(1);
  $("conceito-" + i).textContent = conceito(Number(radio.value));
});

formAval.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("msg-aval").hidden = true;
  const notas = [];
  const total = document.querySelectorAll(".pergunta").length;
  for (let i = 1; i <= total; i++) {
    const marcado = formAval.querySelector(`input[name=p${i}]:checked`);
    if (!marcado) {
      mostrar($("msg-aval"), `Responda a pergunta ${i}.`);
      formAval.querySelector(`[data-pergunta="${i}"]`).scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    notas.push(Number(marcado.value));
  }
  const corpo = { ...credenciais, funcionario_id: atual.id, notas };
  for (const campo of ["pontos_fortes", "pontos_desenvolver", "reconhecimento"]) {
    corpo[campo] = $("t-" + campo).value;
  }

  $("btn-enviar").disabled = true;
  const { ok, data } = await post("/api/avaliacao", corpo);
  $("btn-enviar").disabled = false;
  if (!ok) {
    mostrar($("msg-aval"), data.erro || "Não foi possível salvar a avaliação.");
    return;
  }
  const r = await carregarLiderados();
  formAval.hidden = true;
  etapaLista.hidden = false;
  if (r.ok) desenharLista();
  window.scrollTo({ top: 0, behavior: "smooth" });
});
