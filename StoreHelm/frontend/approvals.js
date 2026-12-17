import { element } from "./dom.js";

const fieldLabels = {
  on_hand_qty: "实物库存",
  name: "商品名称",
  category: "类目",
  short_description: "短描述",
  long_description: "详细描述",
  image_url: "主图地址",
  attributes: "商品属性",
  content_quality: "资料质量",
};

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

function revisionForm(revision, busy, onEdit, onRevise) {
  const form = element("form", "revision-form");
  const label = element("label", "", "修改意见");
  const input = element("textarea");
  input.rows = 3;
  input.value = revision.text;
  input.placeholder = "请说明希望修改的内容";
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
  cancel.addEventListener("click", () => onEdit(null));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const feedback = input.value.trim();
    if (feedback) onRevise(`请修改待审提案 ${revision.id}。\n修改意见：${feedback}`);
  });
  const actions = element("div", "approval-actions");
  actions.append(submit, cancel);
  form.append(label, element("p", "hint", "生成新版提案后，仍需你批准才会执行。"), actions);
  return form;
}

export function renderApprovals(panel, proposals, { busy, revision, submission, onEdit, onDecide, onRevise }) {
  panel.replaceChildren();
  const labels = {pending: "待审批", applying: "处理中", applied: "已更新",
    discarded: "已作废", failed: "执行失败", unknown: "结果待核实"};
  for (const proposal of proposals) {
    const card = element("article", "approval-card");
    card.append(element("h2", "", `${proposal.target_name} #${proposal.target_id} · ${labels[proposal.status]}`));
    if (proposal.note) {
      const label = proposal.kind === "inventory_adjustment" ? "库存调整" : "修改理由";
      card.append(element("p", "", `${label}：${proposal.note}`));
    }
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
        card.append(revisionForm(revision, busy, onEdit, onRevise));
      } else {
        const actions = element("div", "approval-actions");
        const approve = element("button", "confirm", "批准");
        const edit = element("button", "confirm secondary", "修改");
        const reject = element("button", "confirm secondary", "拒绝");
        if (submission?.changeId === proposal.change_id) {
          if (submission.decision === "approve") approve.textContent = "正在执行…";
          else reject.textContent = "正在拒绝…";
        }
        approve.addEventListener("click", () => onDecide(proposal.change_id, "approve"));
        reject.addEventListener("click", () => onDecide(proposal.change_id, "reject"));
        edit.addEventListener("click", () => onEdit(proposal.change_id));
        for (const button of [approve, edit, reject]) button.disabled = Boolean(busy || revision);
        actions.append(approve, edit, reject);
        card.append(actions);
      }
    }
    panel.append(card);
  }
}
