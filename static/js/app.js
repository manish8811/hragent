// HRagent — single-page UI

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const state = {
    tab: "dashboard",
    config: null,
    user: null,
};

// ---------- HTTP ----------

async function api(path, opts = {}) {
    const res = await fetch(path, {
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        ...opts,
        body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    if (res.status === 401) {
        showLogin();
        throw new Error("Not signed in");
    }
    if (!res.ok) {
        let msg = `${res.status} ${res.statusText}`;
        let body = null;
        try {
            body = await res.json();
            const detail = body?.detail;
            if (typeof detail === "string") {
                msg = detail;
            } else if (detail && typeof detail.message === "string") {
                msg = detail.message;
            }
        } catch {}
        const err = new Error(msg);
        err.status = res.status;
        err.body = body;
        throw err;
    }
    if (res.status === 204) return null;
    return res.json();
}

function toast(message, type = "info") {
    const el = $("#toast");
    el.textContent = typeof message === "string" ? message : JSON.stringify(message);
    el.className = "show" + (type === "error" ? " error" : "");
    setTimeout(() => el.classList.remove("show", "error"), 2400);
}

// ---------- Modals ----------

function openModal(id) { $("#" + id).hidden = false; }
function closeModal(id) { $("#" + id).hidden = true; }
document.addEventListener("click", (e) => {
    if (e.target.matches(".modal-overlay")) e.target.hidden = true;
    if (e.target.matches("[data-close]")) e.target.closest(".modal-overlay").hidden = true;
});

// ---------- Row kebab menu (shared across Employees / Leaves / Inbox) ----------

// Menu items per row-type. `danger: true` paints the item red.
const ROW_MENU_ITEMS = {
    employee: [
        { action: "new-leave", label: "New leave" },
        { action: "remove", label: "Remove", danger: true },
    ],
    leave: [
        { action: "delete", label: "Delete leave", danger: true },
    ],
    email: [
        { action: "create-leave", label: "Create leave from this email" },
        { action: "reject", label: "Reject", danger: true },
    ],
};

let rowMenuContext = null;
let rowMenuTrigger = null;

function toggleRowMenu(triggerBtn, context) {
    if (rowMenuTrigger === triggerBtn) {
        closeRowMenu();
        return;
    }
    openRowMenu(triggerBtn, context);
}

function openRowMenu(triggerBtn, context) {
    const menu = $("#row-menu");
    rowMenuContext = context;
    rowMenuTrigger = triggerBtn;
    triggerBtn.setAttribute("aria-expanded", "true");
    // Render items based on context type.
    const items = ROW_MENU_ITEMS[context.type] || [];
    menu.innerHTML = items.map((it) =>
        `<button class="row-menu-item${it.danger ? " row-menu-item-danger" : ""}" data-action="${it.action}">${it.label}</button>`
    ).join("");
    menu.hidden = false;
    const rect = triggerBtn.getBoundingClientRect();
    const top = rect.bottom + window.scrollY + 4;
    const left = rect.right + window.scrollX - menu.offsetWidth;
    menu.style.top = `${top}px`;
    menu.style.left = `${Math.max(8, left)}px`;
}

function closeRowMenu() {
    const menu = $("#row-menu");
    if (rowMenuTrigger) rowMenuTrigger.setAttribute("aria-expanded", "false");
    menu.hidden = true;
    rowMenuContext = null;
    rowMenuTrigger = null;
}

function dispatchRowMenuAction(action) {
    if (!rowMenuContext) return;
    const { type, id } = rowMenuContext;
    closeRowMenu();
    if (type === "employee" && action === "new-leave") return openNewLeaveModal(id);
    if (type === "employee" && action === "remove") return removeEmployee(id);
    if (type === "leave" && action === "delete") return deleteLeave(id);
    if (type === "email" && action === "create-leave") return openNewLeaveFromEmail(id);
    if (type === "email" && action === "reject") return rejectEmail(id);
}

// ---------- Auth view switching ----------

function showLogin() {
    $("#login-view").hidden = false;
    $("#app-view").hidden = true;
    if (state.config) {
        $("#login-brand").textContent = state.config.app_name;
        $("#login-sub").textContent = `Sign in to access ${state.config.company_name}'s HR console.`;
        const note = $("#login-note");
        const btn = $("#login-btn");
        if (!state.config.auth_configured) {
            btn.classList.add("disabled");
            btn.setAttribute("aria-disabled", "true");
            btn.addEventListener("click", (e) => e.preventDefault(), { once: true });
            note.textContent = "Sign-in is not configured yet. Set GOOGLE_OIDC_CLIENT_ID and GOOGLE_OIDC_CLIENT_SECRET in .env and restart the server.";
        } else {
            note.textContent = "Only allowlisted Google accounts can sign in.";
        }
    }
}

function showApp() {
    $("#login-view").hidden = true;
    $("#app-view").hidden = false;
}

async function logout() {
    try { await api("/auth/logout", { method: "POST" }); } catch {}
    state.user = null;
    showLogin();
}

// ---------- Tabs ----------

function showTab(tab) {
    state.tab = tab;
    $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
    $$(".tab").forEach((s) => s.classList.toggle("active", s.id === "tab-" + tab));
    $("#page-title").textContent = {
        dashboard: "Dashboard",
        inbox: "Inbox",
        employees: "Employees",
        reports: "Reports",
    }[tab];
    closeDrawer();
    refreshCurrentTab();
}

function openDrawer() {
    $("#sidebar").classList.add("open");
    $("#scrim").classList.add("show");
}
function closeDrawer() {
    $("#sidebar").classList.remove("open");
    $("#scrim").classList.remove("show");
}

// ---------- Render helpers ----------

function fmtDate(iso) {
    if (!iso) return "—";
    return new Date(iso + (iso.length === 10 ? "T00:00:00" : "")).toLocaleDateString(undefined, {
        year: "numeric", month: "short", day: "numeric",
    });
}
function fmtDateTime(iso) {
    if (!iso) return "—";
    return new Date(iso).toLocaleString(undefined, {
        month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
    });
}
function escapeHtml(s) {
    return (s ?? "").toString()
        .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;").replaceAll("'", "&#039;");
}

// ---------- Renderers ----------

function renderStats(s) {
    $("#stat-leaves").textContent = s.leaves_this_month;

    const inboxBadge = $("#badge-inbox");
    inboxBadge.textContent = s.unprocessed_emails || "";
    inboxBadge.classList.toggle("has-value", s.unprocessed_emails > 0);

    const list = $("#upcoming-list");
    if (!s.upcoming.length) {
        list.innerHTML = `<div class="empty">No upcoming leaves.</div>`;
        return;
    }
    const seeAll = s.upcoming.length >= 5
        ? `<a class="see-all-link" id="see-all-upcoming" href="#">See all upcoming →</a>`
        : "";
    list.innerHTML = s.upcoming.map((l) => `
        <div class="list-item">
            <div>
                <div class="title">${escapeHtml(l.employee_name)} — ${escapeHtml(l.leave_type)}</div>
                <div class="meta">${fmtDate(l.start_date)} → ${fmtDate(l.end_date)} · ${l.days} day(s)</div>
            </div>
        </div>
    `).join("") + seeAll;
}

function viewAllUpcoming() {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const future = new Date(today.getFullYear() + 1, today.getMonth(), today.getDate());
    $("#rep-preset").value = "custom";
    $("#rep-start").value = fmtIso(today);
    $("#rep-end").value = fmtIso(future);
    showTab("reports");
    $("#rep-preset").dispatchEvent(new Event("change"));
}

let emailCache = [];
function renderEmails(emails) {
    emailCache = emails;
    const list = $("#email-list");
    if (!emails.length) {
        list.innerHTML = `<div class="empty">Inbox is empty. Click "Fetch new emails" to pull from Gmail.</div>`;
        return;
    }
    list.innerHTML = emails.map((e) => `
        <div class="list-item">
            <div style="flex:1; min-width:0;">
                <div class="title">${escapeHtml(e.subject)}</div>
                <div class="meta">From ${escapeHtml(e.from_name)} &lt;${escapeHtml(e.from_addr)}&gt; · ${fmtDateTime(e.received_at)}</div>
                <div class="body">${escapeHtml(e.body)}</div>
            </div>
            <div class="actions">
                ${e.processed
                    ? `<span class="pill ${e.status}">${e.status}</span>`
                    : `<button class="menu-btn" data-email-menu="${e.id}" aria-label="More" aria-haspopup="true" aria-expanded="false">⋯</button>`}
            </div>
        </div>
    `).join("");
}

let employeeCache = [];
function renderEmployees(items) {
    employeeCache = items;
    const list = $("#employee-list");
    if (!items.length) {
        list.innerHTML = `<div class="empty">No employees yet. Click "Add employee" to start.</div>`;
        return;
    }
    list.innerHTML = items.map((e) => `
        <div class="list-item">
            <div style="flex:1; min-width:0;">
                <div class="title">${escapeHtml(e.name)}</div>
                <div class="meta">${escapeHtml(e.email)}${e.active ? "" : ` · <span class="pill rejected">inactive</span>`}</div>
            </div>
            <div class="actions">
                <button class="menu-btn" data-emp-menu="${e.id}" aria-label="More" aria-haspopup="true" aria-expanded="false">⋯</button>
            </div>
        </div>
    `).join("");
}

const MONTH_NAMES = ["January","February","March","April","May","June","July","August","September","October","November","December"];

function fmtIso(d) {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
}

function endOfMonth(year, monthIdx) {
    return new Date(year, monthIdx + 1, 0);
}

function computeRange(preset, customStart, customEnd) {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const y = today.getFullYear();
    const m = today.getMonth();
    let start, end, label;
    switch (preset) {
        case "this-month":
            start = new Date(y, m, 1);
            end = endOfMonth(y, m);
            label = `${MONTH_NAMES[m]} ${y}`;
            break;
        case "last-month": {
            start = new Date(y, m - 1, 1);
            end = endOfMonth(y, m - 1);
            label = `${MONTH_NAMES[start.getMonth()]} ${start.getFullYear()}`;
            break;
        }
        case "last-3":
            start = new Date(y, m - 2, 1);
            end = endOfMonth(y, m);
            label = "Last 3 months";
            break;
        case "last-6":
            start = new Date(y, m - 5, 1);
            end = endOfMonth(y, m);
            label = "Last 6 months";
            break;
        case "last-12":
            start = new Date(y, m - 11, 1);
            end = endOfMonth(y, m);
            label = "Last 12 months";
            break;
        case "ytd":
            start = new Date(y, 0, 1);
            end = today;
            label = "Year to date";
            break;
        case "custom":
            if (!customStart || !customEnd) return null;
            start = new Date(customStart + "T00:00:00");
            end = new Date(customEnd + "T00:00:00");
            label = null;
            break;
    }
    return { start, end, label };
}

function rangeSubtitle(start, end) {
    const sameYear = start.getFullYear() === end.getFullYear();
    const startStr = start.toLocaleDateString(undefined, sameYear ? { month: "short", day: "numeric" } : { year: "numeric", month: "short", day: "numeric" });
    const endStr = end.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
    return `${startStr} → ${endStr}`;
}

function renderReport(r, ctx) {
    const root = $("#report-content");
    const start = new Date(r.start_date + "T00:00:00");
    const end = new Date(r.end_date + "T00:00:00");
    const dateRange = rangeSubtitle(start, end);
    const heading = ctx.label || dateRange;
    const showRangeInSub = !!ctx.label && ctx.label !== dateRange;
    const onLeaveToday = ctx.onLeaveToday || [];

    const employeesAffected = Object.keys(r.by_employee).length;
    const sortedEmp = Object.entries(r.by_employee).sort((a, b) => b[1] - a[1]);
    const subBits = r.leaves.length === 0
        ? [`${showRangeInSub ? escapeHtml(dateRange) + " · " : ""}No leave activity in this range`]
        : [
            `${r.totals.leaves} leave${r.totals.leaves === 1 ? "" : "s"}`,
            `${r.totals.days} day${r.totals.days === 1 ? "" : "s"}`,
            `${employeesAffected} employee${employeesAffected === 1 ? "" : "s"}`,
            ...(showRangeInSub ? [escapeHtml(dateRange)] : []),
        ];

    const onLeaveTodayBody = onLeaveToday.length === 0
        ? `<div class="empty" style="padding:6px 0;">Nobody is on leave today.</div>`
        : onLeaveToday.map((l) => `
            <div class="bd-row">
                <span class="bd-label">${escapeHtml(l.employee_name)}</span>
                <span class="bd-meta">${escapeHtml(l.leave_type)} · until ${fmtDate(l.end_date)}</span>
            </div>
        `).join("");

    const daysByEmployeeBody = sortedEmp.length === 0
        ? `<div class="empty" style="padding:6px 0;">No leaves in this range.</div>`
        : sortedEmp.map(([name, days]) => `
            <div class="bd-row">
                <span class="bd-label">${escapeHtml(name)}</span>
                <span class="bd-value">${days}</span>
            </div>
        `).join("");

    const detailBody = r.leaves.length === 0
        ? `<div class="card"><div class="empty">Nothing logged in this range.</div></div>`
        : `<div class="card">
            <h2>Leave detail</h2>
            <div class="report-table">
                ${r.leaves.map((l) => `
                    <div class="report-row">
                        <div class="report-row-main">
                            <div class="report-row-title">${escapeHtml(l.employee_name)}</div>
                            <div class="report-row-sub">${escapeHtml(l.leave_type)} · ${escapeHtml(l.employee_email)}</div>
                        </div>
                        <div class="report-row-dates">
                            <div class="report-row-date">${fmtDate(l.start_date)} → ${fmtDate(l.end_date)}</div>
                        </div>
                        <div class="report-row-kebab">
                            <button class="menu-btn" data-leave-menu="${l.id}" aria-label="More" aria-haspopup="true" aria-expanded="false">⋯</button>
                        </div>
                        ${l.reason ? `<div class="report-row-reason">${escapeHtml(l.reason)}</div>` : ""}
                    </div>
                `).join("")}
            </div>
        </div>`;

    root.innerHTML = `
        <div class="report-header">
            <div class="report-period">${escapeHtml(heading)}</div>
            <div class="report-sub">${subBits.join(" · ")}</div>
        </div>
        <div class="grid grid-2 breakdown-grid">
            <div class="card">
                <h2>On leave today</h2>
                <div class="breakdown-list">${onLeaveTodayBody}</div>
            </div>
            <div class="card">
                <h2>Days by employee</h2>
                <div class="breakdown-list">${daysByEmployeeBody}</div>
            </div>
        </div>
        ${detailBody}
    `;
}

// ---------- Actions ----------

async function refreshDashboard() {
    try {
        const s = await api("/api/stats");
        renderStats(s);
    } catch (e) { if (e.message !== "Not signed in") toast(e.message, "error"); }
}

async function refreshInbox() {
    try {
        const emails = await api("/api/emails");
        renderEmails(emails);
    } catch (e) { if (e.message !== "Not signed in") toast(e.message, "error"); }
}

async function refreshEmployees() {
    try {
        const items = await api("/api/employees");
        renderEmployees(items);
    } catch (e) { if (e.message !== "Not signed in") toast(e.message, "error"); }
}

async function refreshReport() {
    const preset = $("#rep-preset").value;
    const range = computeRange(preset, $("#rep-start").value, $("#rep-end").value);
    if (!range) {
        toast("Pick both From and To dates.", "error");
        return;
    }
    const startIso = fmtIso(range.start);
    const endIso = fmtIso(range.end);
    if (endIso < startIso) {
        toast("End date can't be before start date.", "error");
        return;
    }
    try {
        const [r, s] = await Promise.all([
            api(`/api/reports/range?start=${startIso}&end=${endIso}`),
            api("/api/stats"),
        ]);
        renderReport(r, { label: range.label, onLeaveToday: s.on_leave_today || [] });
        $("#btn-csv").href = `/api/reports/range.csv?start=${startIso}&end=${endIso}`;
    } catch (e) { if (e.message !== "Not signed in") toast(e.message, "error"); }
}

function refreshCurrentTab() {
    if (state.tab === "dashboard") refreshDashboard();
    if (state.tab === "inbox") refreshInbox();
    if (state.tab === "employees") refreshEmployees();
    if (state.tab === "reports") refreshReport();
    if (state.tab !== "dashboard") refreshDashboard(); // keep badges fresh
}

async function fetchEmails() {
    try {
        const r = await api("/api/emails/fetch", { method: "POST" });
        toast(`Fetched ${r.fetched} email(s).`);
        await refreshInbox();
        await refreshDashboard();
    } catch (e) { toast(e.message, "error"); }
}

async function rejectEmail(id) {
    const email = emailCache.find((x) => String(x.id) === String(id));
    if (!email) return;
    if (!confirm(`Reject this leave request from ${email.from_name || email.from_addr}?\n\nThe email will be marked processed and no leave will be created. There's no undo from the UI.`)) {
        return;
    }
    try {
        await api(`/api/emails/${id}/reject`, { method: "POST" });
        toast("Email rejected.");
        await refreshInbox();
        await refreshDashboard();
    } catch (e) { toast(e.message, "error"); }
}

async function deleteLeave(id) {
    if (!confirm("Delete this leave?\n\nThe Google Calendar event will also be removed.")) {
        return;
    }
    try {
        await api(`/api/leaves/${id}`, { method: "DELETE" });
        toast("Leave deleted.");
        await refreshReport();
        await refreshDashboard();
    } catch (e) { toast(e.message, "error"); }
}

// ---------- Employees / manual leave ----------

function openAddEmployeeModal() {
    ["emp-name", "emp-email"].forEach((id) => ($("#" + id).value = ""));
    openModal("modal-employee");
    setTimeout(() => $("#emp-name").focus(), 50);
}

async function submitNewEmployee() {
    const payload = {
        name: $("#emp-name").value.trim(),
        email: $("#emp-email").value.trim(),
    };
    if (!payload.name || !payload.email) {
        toast("Name and email are required.", "error");
        return;
    }
    const btn = $("#emp-submit");
    if (btn.disabled) return;
    btn.disabled = true;
    try {
        await api("/api/employees", { method: "POST", body: payload });
        toast(`Added ${payload.name}.`);
        closeModal("modal-employee");
        await refreshEmployees();
    } catch (e) {
        toast(e.message, "error");
    } finally {
        btn.disabled = false;
    }
}

async function removeEmployee(id) {
    const emp = employeeCache.find((x) => String(x.id) === String(id));
    if (!emp) return;
    if (!confirm(`Remove ${emp.name} from the roster?\n\nThey will stop appearing in the Employees list and incoming emails from ${emp.email} will no longer be fetched. Their leave history is preserved. You can re-add them later with the same email.`)) {
        return;
    }
    try {
        await api(`/api/employees/${id}/deactivate`, { method: "POST" });
        toast(`Removed ${emp.name}.`);
        await refreshEmployees();
    } catch (e) { toast(e.message, "error"); }
}

let newLeaveEmployeeId = null;
let newLeaveSourceEmailId = null;

function prefillNewLeaveModal({ employee, reason = "", sourceEmailId = null }) {
    newLeaveEmployeeId = employee.id;
    newLeaveSourceEmailId = sourceEmailId;
    $("#nl-title").textContent = sourceEmailId ? "Create leave from email" : "New leave";
    $("#nl-employee").textContent = `${employee.name} · ${employee.email}`;
    $("#nl-type").value = "vacation";
    // Default both dates to tomorrow — most leaves are future-dated and
    // single-day. Same-day sick leave is one click back.
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    const tIso = fmtIso(tomorrow);
    $("#nl-start").value = tIso;
    $("#nl-end").value = tIso;
    $("#nl-reason").value = reason;
    openModal("modal-new-leave");
}

function openNewLeaveModal(employeeId) {
    const emp = employeeCache.find((x) => String(x.id) === String(employeeId));
    if (!emp) return;
    prefillNewLeaveModal({ employee: emp });
}

async function openNewLeaveFromEmail(emailId) {
    const email = emailCache.find((x) => String(x.id) === String(emailId));
    if (!email) return;
    if (!employeeCache.length) {
        try { employeeCache = await api("/api/employees"); } catch {}
    }
    const fromAddr = (email.from_addr || "").toLowerCase();
    const emp = employeeCache.find((e) => e.email.toLowerCase() === fromAddr && e.active);
    if (!emp) {
        toast(`${email.from_addr} is not on the roster. Add them on the Employees tab first.`, "error");
        return;
    }
    const firstLine = (email.body || "").split("\n").map(s => s.trim()).find(Boolean) || "";
    const reason = [email.subject, firstLine].filter(Boolean).join(" — ").slice(0, 300);
    prefillNewLeaveModal({ employee: emp, reason, sourceEmailId: email.id });
}

async function submitNewLeave() {
    if (!newLeaveEmployeeId) return;
    const payload = {
        employee_id: newLeaveEmployeeId,
        leave_type: $("#nl-type").value,
        start_date: $("#nl-start").value,
        end_date: $("#nl-end").value,
        reason: $("#nl-reason").value.trim(),
        source_email_id: newLeaveSourceEmailId,
    };
    if (!payload.start_date || !payload.end_date) {
        toast("Pick both start and end dates.", "error");
        return;
    }
    if (payload.end_date < payload.start_date) {
        toast("End date can't be before start date.", "error");
        return;
    }
    const btn = $("#nl-submit");
    if (btn.disabled) return;
    btn.disabled = true;
    const submit = async (body) => {
        const leave = await api("/api/leaves", { method: "POST", body });
        toast(`Leave logged for ${leave.employee_name}.`);
        const wasFromInbox = newLeaveSourceEmailId !== null;
        newLeaveEmployeeId = null;
        newLeaveSourceEmailId = null;
        closeModal("modal-new-leave");
        await refreshDashboard();
        if (wasFromInbox) await refreshInbox();
        if (state.tab === "reports") await refreshReport();
    };
    try {
        await submit(payload);
    } catch (e) {
        if (e.status === 409 && e.body?.detail?.code === "overlap" && !payload.force) {
            const ok = confirm(`${e.body.detail.message}\n\nCreate this leave anyway?`);
            if (ok) {
                try {
                    await submit({ ...payload, force: true });
                } catch (e2) {
                    toast(e2.message, "error");
                }
            }
        } else {
            toast(e.message, "error");
        }
    } finally {
        btn.disabled = false;
    }
}

// ---------- Boot ----------

async function loadConfig() {
    state.config = await api("/api/config");
    $("#brand-name").textContent = state.config.app_name;
    $("#brand-sub").textContent = state.config.company_name;
}

async function loadUser() {
    try {
        const r = await api("/api/me");
        if (r.authenticated) {
            state.user = r.user;
            paintUserChip(r.user);
            return true;
        }
    } catch {}
    return false;
}

function paintUserChip(user) {
    const chip = $("#user-chip");
    chip.hidden = false;
    $("#user-name").textContent = user.name || user.email;
    const av = $("#user-avatar");
    if (user.picture) {
        av.src = user.picture;
        av.hidden = false;
    } else {
        av.hidden = true;
    }
}

function initReportControls() {
    const preset = $("#rep-preset");
    const customLabels = $$(".rep-custom");
    const today = new Date();
    const monthAgo = new Date(today.getFullYear(), today.getMonth() - 1, today.getDate());
    $("#rep-start").value = fmtIso(monthAgo);
    $("#rep-end").value = fmtIso(today);

    const syncCustom = () => {
        const show = preset.value === "custom";
        customLabels.forEach((el) => { el.hidden = !show; });
    };
    preset.addEventListener("change", () => { syncCustom(); refreshReport(); });
    $("#rep-start").addEventListener("change", () => { if (preset.value === "custom") refreshReport(); });
    $("#rep-end").addEventListener("change", () => { if (preset.value === "custom") refreshReport(); });
    syncCustom();
}

function bindEvents() {
    $$(".nav-item").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
    $("#btn-fetch").addEventListener("click", fetchEmails);
    $("#btn-add-employee").addEventListener("click", openAddEmployeeModal);
    $("#emp-submit").addEventListener("click", submitNewEmployee);
    $("#nl-submit").addEventListener("click", submitNewLeave);
    $("#btn-logout").addEventListener("click", logout);

    $("#btn-menu").addEventListener("click", openDrawer);
    $("#scrim").addEventListener("click", closeDrawer);

    // Single delegated handler: kebab toggle, menu-item action, click-outside-closes.
    document.addEventListener("click", (e) => {
        // "See all upcoming" link on the Dashboard.
        if (e.target.closest("#see-all-upcoming")) {
            e.preventDefault();
            return viewAllUpcoming();
        }
        // Kebab pressed?
        const empKebab = e.target.closest("[data-emp-menu]");
        if (empKebab) {
            e.stopPropagation();
            return toggleRowMenu(empKebab, { type: "employee", id: empKebab.dataset.empMenu });
        }
        const leaveKebab = e.target.closest("[data-leave-menu]");
        if (leaveKebab) {
            e.stopPropagation();
            return toggleRowMenu(leaveKebab, { type: "leave", id: leaveKebab.dataset.leaveMenu });
        }
        const emailKebab = e.target.closest("[data-email-menu]");
        if (emailKebab) {
            e.stopPropagation();
            return toggleRowMenu(emailKebab, { type: "email", id: emailKebab.dataset.emailMenu });
        }
        // Menu item pressed?
        const item = e.target.closest("#row-menu .row-menu-item");
        if (item) {
            e.stopPropagation();
            return dispatchRowMenuAction(item.dataset.action);
        }
        // Click outside an open menu → close it.
        const menu = $("#row-menu");
        if (!menu.hidden && !menu.contains(e.target)) closeRowMenu();
    });
    window.addEventListener("scroll", () => { if (!$("#row-menu").hidden) closeRowMenu(); }, true);

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            $$(".modal-overlay").forEach((m) => (m.hidden = true));
            closeDrawer();
            closeRowMenu();
        }
    });
}

(async function main() {
    await loadConfig();
    const authed = await loadUser();
    if (!authed) {
        showLogin();
        return;
    }
    showApp();
    initReportControls();
    bindEvents();
    showTab("dashboard");
})();
