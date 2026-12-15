import { renderSalesCard } from "./sales.js";

const api = "/api/v1/sessions";
const storageKey = "storehelm-active-session";
const fieldLabels = {
  name: "商品名称",
  category: "类目",
  short_description: "短描述",
  long_description: "详细描述",
  image_url: "主图地址",
  attributes: "商品属性",
  content_quality: "资料质量",
};

const sessionList = document.querySelector("#session-list");
const newSession = document.querySelector("#new-session");
const conversation = document.querySelector("#conversation");
const welcome = document.querySelector("#welcome");
const messages = document.querySelector("#messages");
const approvalPanel = document.querySelector("#approval");
const approvalStatus = document.querySelector("#approval-status");
const headerStatus = document.querySelector("#header-status");
const composer = document.querySelector("#composer");
const question = document.querySelector("#question");
const send = document.querySelector("#send");
const error = document.querySelector("#error");

const state = { sessions: [], activeId: null };
let busy = "";
let draftMessage = "";
let proposals = [];
let revision = null;

function createSession() {
  const session = { id: crypto.randomUUID(), sessionId: null, messages: [] };
  state.sessions.unshift(session);
  state.activeId = session.id;
  return session;
}

function activeSession() {
  return state.sessions.find((session) => session.id === state.activeId);
}

function saveSessions() {
  try {
    const id = activeSession()?.sessionId;
    if (id) localStorage.setItem(storageKey, id);
    else localStorage.removeItem(storageKey);
  } catch {
    // 对话和审批仍由 Agent 服务持久化。
  }
}

async function fetchResponse(path, body) {
  const response = await fetch(path, body === undefined ? { cache: "no-store" } : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const message = typeof payload.detail === "string" ? payload.detail : `请求失败（${response.status}）`;
    const failure = new Error(message);
    failure.status = response.status;
    throw failure;
  }
  return response;
}

async function request(path) {
  const response = await fetchResponse(api + path);
  return response.json();
}

async function streamTurn(session, body) {
  const response = await fetchResponse("/api/v1/chat", body);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      let boundary;
      while ((boundary = buffer.indexOf("\n\n")) !== -1) {
        const [eventLine, dataLine] = buffer.slice(0, boundary).split("\n");
        buffer = buffer.slice(boundary + 2);
        if (!eventLine.startsWith("event: ") || !dataLine?.startsWith("data: ")) continue;

        const payload = JSON.parse(dataLine.slice(6));
        switch (eventLine.slice(7)) {
          case "session":
            session.sessionId = payload.session_id;
            saveSessions();
            break;
          case "token":
            appendToken(payload.text);
            break;
          case "ui":
            messages.querySelector("[data-stream-answer]")?.removeAttribute("data-stream-answer");
            messages.append(renderSalesCard(payload));
            conversation.scrollTop = conversation.scrollHeight;
            break;
          case "done":
            result = payload;
            break;
          case "error":
            throw new Error(payload.detail);
        }
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
  if (!result) throw new Error("连接中断，未收到完整回复");
  session.messages = result.messages;
  proposals = result.changes;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function showError(message = "") {
  approvalStatus.hidden = true;
  error.textContent = message;
  error.hidden = !message;
}

function showDecision(proposal) {
  const { target_name, status, result } = proposal;
  if (status === "failed" || status === "unknown") {
    const label = status === "failed" ? "更新失败" : "更新结果待核实";
    showError(`${target_name} · ${label}。${result || ""}`);
    return;
  }
  const text = {
    applied: `✓ ${target_name} 已更新`,
    discarded: `已拒绝对「${target_name}」的修改`,
    applying: `正在更新「${target_name}」…`,
  };
  approvalStatus.dataset.status = status;
  approvalStatus.textContent = text[status];
  approvalStatus.hidden = false;
}

function renderMessage(message) {
  const { role, text } = message;
  if (role === "ui") return renderSalesCard(message);
  const item = element("article", `message message-${role}`);
  if (role !== "status") {
    item.append(element("p", "message-role", role === "user" ? "你" : "StoreHelm"));
  }
  const content = element("p", "message-text");
  if (role === "assistant") {
    for (const part of text.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/g)) {
      if (part.startsWith("**") && part.endsWith("**")) content.append(element("strong", "", part.slice(2, -2)));
      else if (part.startsWith("`") && part.endsWith("`")) content.append(element("code", "", part.slice(1, -1)));
      else content.append(document.createTextNode(part));
    }
  } else {
    content.textContent = text;
  }
  item.append(content);
  return item;
}

function appendToken(text) {
  let output = messages.querySelector("[data-stream-answer] .message-text");
  if (!output) {
    const item = renderMessage({ role: "assistant", text: "" });
    item.dataset.streamAnswer = "";
    messages.append(item);
    output = item.querySelector(".message-text");
  }
  output.textContent += text;
  conversation.scrollTop = conversation.scrollHeight;
}

function displayField(value) {
  if (value === undefined) return "未记录";
  if (value === null) return "未填写";
  return typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

function appendChange(list, label, before, after) {
  const row = element("div");
  row.append(element("dt", "", label),
    element("dd", "", `原值：${before === undefined ? "不存在" : displayField(before)}`),
    element("dd", "", `拟改为：${after === undefined ? "删除" : displayField(after)}`));
  list.append(row);
}

function revisionForm() {
  const form = element("form", "revision-form");
  const label = element("label", "", "修改意见");
  const input = element("textarea");
  input.rows = 3;
  input.value = revision.text;
  input.placeholder = "例如：标题再简短一点，保留原来的描述";
  input.required = true;
  input.disabled = Boolean(busy);
  label.append(input);
  const submit = element("button", "confirm", "提交修改意见");
  submit.type = "submit";
  submit.disabled = Boolean(busy) || !input.value.trim();
  input.addEventListener("input", () => {
    revision.text = input.value;
    submit.disabled = !input.value.trim();
  });
  const cancel = element("button", "confirm secondary", "取消");
  cancel.type = "button";
  cancel.disabled = Boolean(busy);
  cancel.addEventListener("click", () => {
    revision = null;
    renderApproval();
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const feedback = input.value.trim();
    if (feedback) sendMessage(`请修改待审提案 ${revision.id}。\n修改意见：${feedback}`);
  });
  const actions = element("div", "approval-actions");
  actions.append(submit, cancel);
  form.append(label, element("p", "hint", "生成新版提案后，仍需你批准才会更新商品。"), actions);
  return form;
}

function renderApproval(submission) {
  approvalPanel.replaceChildren();
  const labels = {pending: "待审批", applying: "处理中", applied: "已更新",
    discarded: "已作废", failed: "执行失败", unknown: "结果待核实"};
  for (const proposal of proposals) {
    const card = element("article", "approval-card");
    card.append(element("h2", "", `${proposal.target_name} #${proposal.target_id} · ${labels[proposal.status]}`));
    if (proposal.note) card.append(element("p", "", `修改理由：${proposal.note}`));
    const changes = element("dl", "change-list");
    for (const [field, value] of Object.entries(proposal.after_values)) {
      const original = proposal.before_values[field];
      if (field === "attributes" && proposal.kind === "product_content_update") {
        const before = original ?? {};
        for (const key of new Set([...Object.keys(before), ...Object.keys(value)])) {
          const oldValue = Object.hasOwn(before, key) ? before[key] : undefined;
          const newValue = Object.hasOwn(value, key) ? value[key] : undefined;
          if (JSON.stringify(oldValue) !== JSON.stringify(newValue)) {
            appendChange(changes, `商品属性 · ${key}`, oldValue, newValue);
          }
        }
      } else {
        appendChange(changes, fieldLabels[field] ?? field, original, value);
      }
    }
    card.append(changes);
    if (proposal.result) card.append(element("p", "", proposal.result));
    if (proposal.status === "pending") {
      if (revision?.id === proposal.change_id) {
        card.append(revisionForm());
      } else {
        const actions = element("div", "approval-actions");
        const approve = element("button", "confirm", "批准");
        const edit = element("button", "confirm secondary", "修改");
        const reject = element("button", "confirm secondary", "拒绝");
        if (submission?.changeId === proposal.change_id) {
          if (submission.decision === "approve") approve.textContent = "正在执行…";
          else reject.textContent = "正在拒绝…";
        }
        approve.addEventListener("click", () => submitDecision(proposal.change_id, "approve"));
        reject.addEventListener("click", () => submitDecision(proposal.change_id, "reject"));
        edit.addEventListener("click", () => {
          revision = { id: proposal.change_id, text: "" };
          showError();
          renderApproval();
          approvalPanel.querySelector("textarea").focus();
        });
        for (const button of [approve, edit, reject]) button.disabled = Boolean(busy || revision);
        actions.append(approve, edit, reject);
        card.append(actions);
      }
    }
    approvalPanel.append(card);
  }
}

function render({ submission, scrollToBottom = true } = {}) {
  const session = activeSession();
  sessionList.replaceChildren();
  for (const entry of state.sessions) {
    const firstQuestion = entry.messages.find((message) => message.role === "user")?.text;
    const title = entry.title ?? (firstQuestion ? Array.from(firstQuestion.trim()).slice(0, 80).join("") : "新会话");
    const button = element("button", "session-button", title);
    button.type = "button";
    button.title = title;
    button.disabled = Boolean(busy);
    if (entry.id === session.id) button.setAttribute("aria-current", "true");
    button.addEventListener("click", () => selectSession(entry.id));
    const row = element("li");
    row.append(button);
    sessionList.append(row);
  }

  welcome.hidden = Boolean(session.messages.length || proposals.length || draftMessage);
  headerStatus.hidden = !proposals.some(item => item.status === "pending");
  messages.replaceChildren(...session.messages.map(renderMessage));
  if (draftMessage) messages.append(renderMessage({ role: "user", text: draftMessage }));
  if (busy === "message") messages.append(renderMessage({ role: "status", text: "正在处理消息…" }));
  if (busy === "sync") messages.append(renderMessage({ role: "status", text: "正在恢复会话…" }));

  newSession.disabled = Boolean(busy);
  question.disabled = Boolean(busy);
  send.disabled = question.disabled || !question.value.trim();
  for (const button of welcome.querySelectorAll("button")) button.disabled = Boolean(busy);
  renderApproval(submission);
  if (scrollToBottom) conversation.scrollTop = conversation.scrollHeight;
}

async function selectSession(id) {
  if (busy) return;
  state.activeId = id;
  revision = null;
  saveSessions();
  proposals = [];
  question.value = "";
  showError();
  const sessionId = activeSession().sessionId;
  if (!sessionId) {
    render();
    return;
  }
  busy = "sync";
  render();
  try {
    await syncSession(activeSession());
  } catch (failure) {
    showError(`会话状态读取失败。${failure.message}`);
  } finally {
    busy = "";
    render();
  }
}

async function syncSession(session) {
  const snapshot = await request(`/${session.sessionId}`);
  session.messages = snapshot.messages;
  proposals = snapshot.changes;
}

async function sendMessage(revisionMessage = "") {
  const text = revisionMessage || question.value.trim();
  if (busy || !text) return;
  const session = activeSession();
  busy = "message";
  draftMessage = text;
  if (!revisionMessage) question.value = "";
  showError();
  render();
  try {
    const body = { message: text };
    if (session.sessionId) body.session_id = session.sessionId;
    await streamTurn(session, body);
  } catch (failure) {
    if (!revisionMessage) question.value = text;
    if (session.sessionId) {
      await syncSession(session).catch(() => {});
    }
    showError(failure.message);
  } finally {
    if (revision && !proposals.some(item => item.change_id === revision.id && item.status === "pending")) {
      revision = null;
    }
    busy = "";
    draftMessage = "";
    render();
    if (revisionMessage && revision) approvalPanel.querySelector("textarea").focus();
    else question.focus();
  }
}

async function submitDecision(changeId, decision) {
  if (busy) return;
  busy = "approval";
  showError();
  render({ submission: { changeId, decision }, scrollToBottom: false });
  try {
    const response = await fetchResponse(`/api/v1/changes/${changeId}/decision`, { decision });
    const updated = await response.json();
    proposals = proposals.map(item => item.change_id === changeId ? updated : item);
    showDecision(updated);
  } catch (failure) {
    await syncSession(activeSession()).catch(() => {});
    showError(failure.message);
  } finally {
    busy = "";
    render({ scrollToBottom: false });
  }
}

newSession.addEventListener("click", () => {
  revision = null;
  if (activeSession().sessionId || activeSession().messages.length) createSession();
  proposals = [];
  question.value = "";
  showError();
  saveSessions();
  render();
  question.focus();
});
composer.addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage();
});
question.addEventListener("input", () => { send.disabled = !question.value.trim(); });
question.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    composer.requestSubmit();
  }
});
for (const button of welcome.querySelectorAll("[data-question]")) {
  button.addEventListener("click", () => {
    question.value = button.dataset.question;
    send.disabled = false;
    question.focus();
  });
}

async function initialize() {
  busy = "sync";
  createSession();
  render();
  try {
    const sessions = await request("");
    state.sessions.push(...sessions.map(session => ({
      id: session.session_id, sessionId: session.session_id, title: session.title, messages: [],
    })));
    let previous;
    try {
      previous = localStorage.getItem(storageKey);
      const legacyKey = "storehelm-active-thread";
      const legacyId = localStorage.getItem(legacyKey);
      if (!previous && legacyId) {
        previous = legacyId;
        localStorage.setItem(storageKey, previous);
      }
      if (legacyId !== null) localStorage.removeItem(legacyKey);
    } catch {}
    const selected = previous && state.sessions.find(session => session.sessionId === previous);
    if (selected) {
      state.sessions.shift();
      state.activeId = selected.id;
      await syncSession(selected);
    }
  } catch (failure) {
    showError(failure.message);
  } finally {
    busy = "";
    render();
  }
}

initialize();
