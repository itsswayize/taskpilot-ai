const state = {
  currentView: "dashboard",
  projects: [],
  tasksById: new Map(),
  lastProcessedNoteId: null,
  activeProjectId: null,
};

const $ = (selector, root = document) => root.querySelector(selector);
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#039;",
}[char]));

function toast(message, error = false) {
  const element = document.createElement("div");
  element.className = `toast${error ? " error" : ""}`;
  element.setAttribute("role", error ? "alert" : "status");
  element.textContent = message;
  $("#toastContainer").appendChild(element);
  setTimeout(() => element.remove(), 3500);
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      ...options,
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    });
  } catch {
    throw new Error("Cannot reach TaskPilot. Check that the local server is running.");
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((issue) => issue.msg).join(" ")
      : data.detail;
    throw new Error(detail || "The request could not be completed.");
  }
  return data;
}

function switchView(view) {
  if (!$("#" + view + "View")) return;
  state.currentView = view;
  document.querySelectorAll(".view").forEach((section) => section.classList.toggle("active", section.id === `${view}View`));
  document.querySelectorAll(".nav-item").forEach((button) => button.classList.toggle("active", button.dataset.view === view));
  const names = { dashboard: "Dashboard", notes: "Smart Notes", tasks: "My Tasks", projects: "Projects", focus: "Daily Focus", ask: "Ask" };
  $("#pageTitle").textContent = names[view];
  $("#pageHeading").hidden = view === "dashboard";
  $("#primaryNav").classList.remove("open");
  $(".site-header").classList.remove("menu-open");
  $("#mobileMenuToggle").setAttribute("aria-expanded", "false");

  if (view === "dashboard") loadDashboard();
  if (view === "notes") loadProjectsOptions().catch((error) => toast(error.message, true));
  if (view === "tasks") loadTasks();
  if (view === "projects") loadProjects();
  if (view === "focus") loadFocus();
}

document.addEventListener("click", (event) => {
  const nav = event.target.closest("[data-view]");
  if (nav) {
    event.preventDefault();
    switchView(nav.dataset.view);
  }
});

$("#quickAdd").addEventListener("click", () => {
  resetNoteComposer();
  switchView("notes");
});

$("#mobileMenuToggle").addEventListener("click", () => {
  const header = $(".site-header");
  const expanded = header.classList.toggle("menu-open");
  $("#mobileMenuToggle").setAttribute("aria-expanded", String(expanded));
});

$("#profileButton").addEventListener("click", () => {
  const menu = $("#profileMenu");
  const opening = menu.hidden;
  menu.hidden = !opening;
  $("#profileButton").setAttribute("aria-expanded", String(opening));
});

document.addEventListener("click", (event) => {
  if (!event.target.closest(".profile-button, .profile-menu")) {
    $("#profileMenu").hidden = true;
    $("#profileButton").setAttribute("aria-expanded", "false");
  }
});

$("#globalSearch").addEventListener("focus", () => {
  $(".global-search").classList.add("search-open");
});
$(".global-search").addEventListener("click", (event) => {
  if (window.matchMedia("(max-width: 640px)").matches && !$(".global-search").classList.contains("search-open")) {
    event.preventDefault();
    $(".global-search").classList.add("search-open");
    $("#globalSearch").focus();
  }
});
$("#globalSearch").addEventListener("blur", () => {
  if (!$("#globalSearch").value) $(".global-search").classList.remove("search-open");
});
$("#globalSearch").addEventListener("input", () => {
  const query = $("#globalSearch").value;
  $("#taskSearch").value = query;
  if (state.currentView !== "tasks") {
    switchView("tasks");
    return;
  }
  loadTasks();
});
document.addEventListener("keydown", (event) => {
  const target = event.target;
  const isEditing = target instanceof HTMLElement &&
    (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
  if (event.key === "/" && !isEditing) {
    event.preventDefault();
    $("#globalSearch").focus();
  }
  if (event.key === "Escape") {
    $("#profileMenu").hidden = true;
    $(".site-header").classList.remove("menu-open");
    $("#mobileMenuToggle").setAttribute("aria-expanded", "false");
  }
});

async function loadProjectsOptions() {
  state.projects = await api("/api/projects");
  const options = state.projects.map((project) =>
    `<option value="${project.id}">${escapeHtml(project.name)}</option>`).join("");
  const projectSelects = [
    ["#noteProject", "No project"],
    ["#projectFilter", "All projects"],
    ["#editProject", "No project"],
  ];
  for (const [selector, emptyLabel] of projectSelects) {
    const select = $(selector);
    const selectedProjectId = select.value;
    select.innerHTML = `<option value="">${emptyLabel}</option>${options}`;
    if (state.projects.some((project) => String(project.id) === selectedProjectId)) {
      select.value = selectedProjectId;
    }
  }
}

function todayInJohannesburg() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Africa/Johannesburg",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const values = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
  return `${values.year}-${values.month}-${values.day}`;
}

function formatDate(value, options = { day: "numeric", month: "short", year: "numeric" }) {
  if (!value) return "";
  const [year, month, day] = value.split("-").map(Number);
  return new Intl.DateTimeFormat("en-ZA", { ...options, timeZone: "Africa/Johannesburg" })
    .format(new Date(Date.UTC(year, month - 1, day, 12)));
}

function rememberTasks(tasks) {
  for (const task of tasks) state.tasksById.set(task.id, task);
}

function taskRow(task, options = {}) {
  rememberTasks([task]);
  const today = todayInJohannesburg();
  const overdue = task.status === "pending" && task.due_date && task.due_date < today;
  const dueSoon = task.status === "pending" && task.due_date && !overdue && task.due_date <= addDays(today, 3);
  const detail = task.description ? `<p class="task-description">${escapeHtml(task.description)}</p>` : "";
  const owner = task.owner ? `Owner: ${escapeHtml(task.owner)}` : "Owner not assigned";
  const deadline = task.due_date
    ? `<span class="deadline-tag ${overdue ? "overdue" : dueSoon ? "soon" : ""}">${overdue ? "Overdue · " : ""}${formatDate(task.due_date)}</span>`
    : '<span class="deadline-tag">No deadline</span>';
  return `<article class="task-row ${overdue ? "overdue" : ""} ${task.status === "completed" ? "completed" : ""}" data-task-id="${task.id}">
    <button class="task-check" type="button" aria-label="${task.status === "completed" ? "Reopen" : "Complete"} ${escapeHtml(task.title)}" title="${task.status === "completed" ? "Reopen task" : "Complete task"}">${task.status === "completed" ? "✓" : ""}</button>
    <div class="task-copy">
      <h3 class="task-title">${escapeHtml(task.title)}</h3>
      ${detail}
      <div class="task-subline"><span>${owner}</span>${deadline}${options.showStatus ? `<span class="status-tag ${task.status}">${task.status}</span>` : ""}</div>
    </div>
    <div class="task-actions"><span class="priority ${escapeHtml(task.priority)}">${escapeHtml(task.priority)}</span><button class="edit-task" type="button" aria-label="Edit ${escapeHtml(task.title)}" title="Edit task">···</button></div>
  </article>`;
}

function addDays(dateString, days) {
  const [year, month, day] = dateString.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day + days, 12));
  return date.toISOString().slice(0, 10);
}

function noteListItem(note) {
  return `<button class="note-list-item" type="button" data-note-id="${note.id}">
    <span class="note-list-title">${escapeHtml(note.title)}</span>
    <span class="note-list-summary">${escapeHtml(note.summary || "No summary available.")}</span>
    <span class="note-list-meta">${formatDate(note.note_date, { day: "numeric", month: "short" })}</span>
  </button>`;
}

function setLoading(container, message = "Loading…") {
  container.innerHTML = `<div class="empty-state loading-state" role="status">${escapeHtml(message)}</div>`;
}

async function loadDashboard() {
  setLoading($("#focusPreview"), "Loading your priorities…");
  try {
    const [dashboard, projects] = await Promise.all([api("/api/dashboard"), api("/api/projects")]);
    state.projects = projects;
    const metrics = [
      ["Open tasks", dashboard.pending_tasks, ""],
      ["Due today", dashboard.tasks_due_today, "today"],
      ["Completed", dashboard.completed_tasks, ""],
      ["Overdue", dashboard.overdue_tasks, "alert"],
    ];
    $("#statsGrid").innerHTML = metrics.map(([label, count, style]) =>
      `<div class="stat-card ${style}"><span>${label}</span><strong>${count}</strong></div>`).join("");

    const now = new Date(new Date().toLocaleString("en-US", { timeZone: "Africa/Johannesburg" })).getHours();
    $("#welcomeTitle").textContent = now < 12 ? "Good morning" : now < 18 ? "Good afternoon" : "Good evening";
    const attention = dashboard.overdue_tasks + dashboard.tasks_due_today;
    $("#welcomeCopy").textContent = attention
      ? `You have ${dashboard.overdue_tasks} overdue ${dashboard.overdue_tasks === 1 ? "task" : "tasks"} and ${dashboard.tasks_due_today} due today.`
      : `${dashboard.pending_tasks ? `You have ${dashboard.pending_tasks} open tasks to move forward.` : "You’re all caught up. Make space for what’s next."}`;

    const priorityItems = uniqueTasks([
      ...dashboard.overdue,
      ...dashboard.due_today,
      ...dashboard.high_priority,
    ]).slice(0, 6);
    $("#focusPreview").innerHTML = priorityItems.length
      ? priorityItems.map((task) => taskRow(task)).join("")
      : '<div class="empty-state">No urgent tasks right now. You’re in a good place.</div>';

    $("#upcomingPreview").innerHTML = dashboard.upcoming.length
      ? dashboard.upcoming.slice(0, 6).map((task) => taskRow(task)).join("")
      : '<div class="empty-state">No upcoming deadlines. Enjoy the breathing room.</div>';

    $("#recentNotes").innerHTML = dashboard.recent_notes.length
      ? dashboard.recent_notes.map(noteListItem).join("")
      : '<div class="empty-state">Your processed notes will appear here.</div>';

    $("#dashboardProjects").innerHTML = projects.length
      ? projects.slice(0, 4).map((project) => {
        const total = project.task_count || 0;
        const completed = project.completed_task_count || 0;
        const percent = total ? Math.round(completed / total * 100) : 0;
        return `<button class="dashboard-project" type="button" data-project-id="${project.id}">
          <span class="dashboard-project-top"><strong>${escapeHtml(project.name)}</strong><span>${total - completed} open</span></span>
          <span class="progress-track"><span style="width:${percent}%"></span></span>
        </button>`;
      }).join("")
      : '<div class="empty-state">Create a project to group related work.</div>';
  } catch (error) {
    toast(error.message, true);
    $("#focusPreview").innerHTML = '<div class="empty-state">We couldn’t load your dashboard. Please try again.</div>';
  }
}

function uniqueTasks(tasks) {
  return [...new Map(tasks.map((task) => [task.id, task])).values()];
}

async function loadTasks() {
  setLoading($("#taskList"), "Loading tasks…");
  try {
    await loadProjectsOptions();
    const params = new URLSearchParams();
    if ($("#taskSearch").value.trim()) params.set("search", $("#taskSearch").value.trim());
    if ($("#statusFilter").value) params.set("status", $("#statusFilter").value);
    if ($("#priorityFilter").value) params.set("priority", $("#priorityFilter").value);
    if ($("#projectFilter").value) params.set("project_id", $("#projectFilter").value);
    const tasks = await api(`/api/tasks?${params}`);
    $("#taskList").innerHTML = tasks.length
      ? tasks.map((task) => taskRow(task, { showStatus: true })).join("")
      : '<div class="empty-state">No tasks match these filters. Try changing your search or filters.</div>';
  } catch (error) {
    toast(error.message, true);
    $("#taskList").innerHTML = '<div class="empty-state">Tasks couldn’t be loaded. Please try again.</div>';
  }
}

async function openTaskDialog(taskId) {
  try {
    await loadProjectsOptions();
    const task = await api(`/api/tasks/${taskId}`);
    state.tasksById.set(task.id, task);
    $("#editTaskId").value = task.id;
    $("#editTitle").value = task.title;
    $("#editDescription").value = task.description || "";
    $("#editOwner").value = task.owner || "";
    $("#editDueDate").value = task.due_date || "";
    $("#editPriority").value = task.priority;
    $("#editStatus").value = task.status;
    $("#editProject").value = task.project_id || "";
    $("#taskDialog").showModal();
  } catch (error) {
    toast(error.message, true);
  }
}

async function refreshCurrentView() {
  if (state.currentView === "dashboard") await loadDashboard();
  if (state.currentView === "tasks") await loadTasks();
  if (state.currentView === "focus") await loadFocus();
  if (state.currentView === "projects") await loadProjects();
  if (state.currentView === "notes" && state.lastProcessedNoteId) {
    const note = await api(`/api/notes/${state.lastProcessedNoteId}`);
    renderProcessedNote(note);
  }
  if ($("#projectDetailDialog").open && state.activeProjectId) {
    await openProjectDetail(state.activeProjectId, false);
  }
}

document.addEventListener("click", async (event) => {
  const checkButton = event.target.closest(".task-check");
  if (checkButton) {
    const taskId = Number(checkButton.closest("[data-task-id]").dataset.taskId);
    const task = state.tasksById.get(taskId);
    if (!task) {
      toast("Task details are out of date. Refresh the view and try again.", true);
      return;
    }
    try {
      const updated = await api(`/api/tasks/${taskId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: task.status === "completed" ? "pending" : "completed" }),
      });
      state.tasksById.set(taskId, updated);
      toast(updated.status === "completed" ? "Task completed." : "Task reopened.");
      await refreshCurrentView();
    } catch (error) {
      toast(error.message, true);
    }
    return;
  }

  const editButton = event.target.closest(".edit-task");
  if (editButton) {
    await openTaskDialog(Number(editButton.closest("[data-task-id]").dataset.taskId));
    return;
  }

  const noteButton = event.target.closest("[data-note-id]");
  if (noteButton) {
    await openSavedNote(Number(noteButton.dataset.noteId));
    return;
  }

  const projectButton = event.target.closest("[data-project-id]");
  if (projectButton && projectButton.classList.contains("dashboard-project")) {
    await openProjectDetail(Number(projectButton.dataset.projectId));
  }
});

$("#taskEditForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (event.submitter?.value === "cancel") {
    $("#taskDialog").close();
    return;
  }
  const id = $("#editTaskId").value;
  const payload = {
    title: $("#editTitle").value.trim(),
    description: $("#editDescription").value.trim() || null,
    owner: $("#editOwner").value.trim() || null,
    due_date: $("#editDueDate").value || null,
    priority: $("#editPriority").value,
    status: $("#editStatus").value,
    project_id: $("#editProject").value ? Number($("#editProject").value) : null,
  };
  try {
    await api(`/api/tasks/${id}`, { method: "PATCH", body: JSON.stringify(payload) });
    $("#taskDialog").close();
    toast("Task updated.");
    await refreshCurrentView();
  } catch (error) {
    toast(error.message, true);
  }
});

$("#deleteTask").addEventListener("click", async () => {
  const id = $("#editTaskId").value;
  if (!window.confirm("Delete this task? This cannot be undone.")) return;
  try {
    await api(`/api/tasks/${id}`, { method: "DELETE" });
    $("#taskDialog").close();
    toast("Task deleted.");
    await refreshCurrentView();
  } catch (error) {
    toast(error.message, true);
  }
});

["taskSearch", "statusFilter", "priorityFilter", "projectFilter"].forEach((id) => {
  const control = $(`#${id}`);
  if (id !== "taskSearch") control.addEventListener("change", loadTasks);
});

async function loadProjects() {
  setLoading($("#projectGrid"), "Loading projects…");
  try {
    state.projects = await api("/api/projects");
    $("#projectGrid").innerHTML = state.projects.length ? state.projects.map(projectCard).join("") :
      '<div class="empty-state" style="grid-column:1/-1">No projects yet. Create one to organize notes and tasks.</div>';
  } catch (error) {
    toast(error.message, true);
    $("#projectGrid").innerHTML = '<div class="empty-state" style="grid-column:1/-1">Projects couldn’t be loaded. Please try again.</div>';
  }
}

function projectCard(project) {
  const total = project.task_count || 0;
  const completed = project.completed_task_count || 0;
  const open = total - completed;
  const percent = total ? Math.round(completed / total * 100) : 0;
  return `<article class="project-card" data-project-card="${project.id}">
    <h3>${escapeHtml(project.name)}</h3>
    <p class="project-description">${total ? `${open} open ${open === 1 ? "task" : "tasks"} · ${completed} completed` : "No tasks added yet."}</p>
    <div class="progress-track" role="progressbar" aria-label="${escapeHtml(project.name)} progress" aria-valuenow="${percent}" aria-valuemin="0" aria-valuemax="100"><span style="width:${percent}%"></span></div>
    <div class="project-card-footer"><span>${total} ${total === 1 ? "task" : "tasks"}</span><span>${percent}% complete</span></div>
    <div class="project-actions">
      <button class="secondary-button view-project" data-project-id="${project.id}" type="button">Open project</button>
      <button class="icon-button edit-project" data-project-id="${project.id}" type="button" aria-label="Rename ${escapeHtml(project.name)}" title="Rename project">···</button>
    </div>
  </article>`;
}

$("#newProject").addEventListener("click", () => {
  $("#editProjectId").value = "";
  $("#projectDialogTitle").textContent = "Create project";
  $("#projectName").value = "";
  $("#projectDialog").showModal();
});

$("#projectGrid").addEventListener("click", async (event) => {
  const openButton = event.target.closest(".view-project");
  if (openButton) {
    await openProjectDetail(Number(openButton.dataset.projectId));
    return;
  }
  const renameButton = event.target.closest(".edit-project");
  if (!renameButton) return;
  const project = state.projects.find((item) => item.id === Number(renameButton.dataset.projectId));
  if (!project) return;
  $("#editProjectId").value = project.id;
  $("#projectDialogTitle").textContent = "Rename project";
  $("#projectName").value = project.name;
  $("#projectDialog").showModal();
});

async function openProjectDetail(projectId, showDialog = true) {
  try {
    state.activeProjectId = projectId;
    const project = await api(`/api/projects/${projectId}`);
    rememberTasks(project.tasks);
    $("#projectDetailTitle").textContent = project.name;
    $("#projectDetailContent").innerHTML = `
      <div class="project-detail-summary"><span>${project.tasks.length} tasks</span><span>${project.notes.length} notes</span></div>
      <div class="form-row">
        <section class="project-detail-section"><p class="eyebrow">TASKS</p>
          ${project.tasks.length ? project.tasks.map((task) => taskRow(task, { showStatus: true })).join("") : '<div class="empty-state">No tasks in this project yet.</div>'}
        </section>
        <section class="project-detail-section">
          <div class="project-detail-section-header"><p class="eyebrow">NOTES</p><button class="secondary-button create-project-note" data-project-id="${project.id}" type="button">Add note <span aria-hidden="true">+</span></button></div>
          ${project.notes.length ? project.notes.map(noteListItem).join("") : '<div class="empty-state">No notes in this project yet.</div>'}
        </section>
      </div>
      <div class="dialog-actions"><button class="danger-button" id="deleteProject" type="button">Delete project</button></div>`;
    if (showDialog && !$("#projectDetailDialog").open) $("#projectDetailDialog").showModal();
  } catch (error) {
    toast(error.message, true);
  }
}

$("#closeProjectDetail").addEventListener("click", () => {
  state.activeProjectId = null;
  $("#projectDetailDialog").close();
});
$("#projectDetailDialog").addEventListener("close", () => {
  state.activeProjectId = null;
});

$("#projectDetailContent").addEventListener("click", async (event) => {
  const addNoteButton = event.target.closest(".create-project-note");
  if (addNoteButton) {
    const projectId = Number(addNoteButton.dataset.projectId);
    const projectName = state.projects.find((project) => project.id === projectId)?.name;
    $("#projectDetailDialog").close();
    resetNoteComposer();
    switchView("notes");
    try {
      await loadProjectsOptions();
      $("#noteProject").value = String(projectId);
      $("#noteTitle").focus();
      toast(`New note will be added to ${projectName || "the selected project"}.`);
    } catch (error) {
      toast(error.message, true);
    }
    return;
  }

  if (!event.target.closest("#deleteProject")) return;
  const id = state.activeProjectId;
  if (!id || !window.confirm("Delete this project? Its notes and tasks will remain without a project.")) return;
  try {
    await api(`/api/projects/${id}`, { method: "DELETE" });
    $("#projectDetailDialog").close();
    toast("Project deleted. Notes and tasks were kept.");
    await loadProjects();
  } catch (error) {
    toast(error.message, true);
  }
});

$("#projectForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (event.submitter?.value === "cancel") {
    $("#projectDialog").close();
    return;
  }
  const id = $("#editProjectId").value;
  try {
    const payload = { name: $("#projectName").value.trim() };
    if (id) await api(`/api/projects/${id}`, { method: "PATCH", body: JSON.stringify(payload) });
    else await api("/api/projects", { method: "POST", body: JSON.stringify(payload) });
    $("#projectDialog").close();
    toast(id ? "Project renamed." : "Project created.");
    await loadProjects();
  } catch (error) {
    toast(error.message, true);
  }
});

async function loadFocus() {
  setLoading($("#focusSections"), "Planning your focus…");
  try {
    const dashboard = await api("/api/dashboard");
    const sections = [
      ["Overdue", dashboard.overdue, "Past due dates that still need attention."],
      ["Due today", dashboard.due_today, "Tasks to move forward today."],
      ["High priority", dashboard.high_priority, "Important work without a completion yet."],
      ["Upcoming", dashboard.upcoming, "The next deadlines on your calendar."],
    ];
    for (const [, tasks] of sections) rememberTasks(tasks);
    $("#focusSections").innerHTML = sections.map(([title, tasks, description]) =>
      `<section class="focus-column"><p class="eyebrow">DAILY FOCUS</p><h2>${title}</h2><p class="section-copy">${description}</p>
        ${tasks.length ? tasks.map((task) => taskRow(task)).join("") : '<div class="empty-state">Nothing to show here.</div>'}
      </section>`).join("");
  } catch (error) {
    toast(error.message, true);
    $("#focusSections").innerHTML = '<div class="empty-state">Daily Focus couldn’t be loaded. Please try again.</div>';
  }
}

function renderProcessedNote(note) {
  state.lastProcessedNoteId = note.id;
  rememberTasks(note.tasks);
  $("#resultTitle").textContent = note.title;
  $("#noteResult").classList.remove("empty-state");
  $("#noteResult").innerHTML = `
    <div class="ai-notice"><span aria-hidden="true">✦</span><span><strong>AI suggestions</strong> — review details and edit tasks before relying on them.</span></div>
    <p class="eyebrow">SUMMARY</p>
    <div class="summary-box">${escapeHtml(note.summary || "No summary was returned.")}</div>
    ${note.key_points.length ? `<h3 class="result-section-title">Key points</h3><ul class="key-list">${note.key_points.map((point) => `<li>${escapeHtml(point)}</li>`).join("")}</ul>` : ""}
    <h3 class="result-section-title">Action items <span class="suggestion-label">AI suggested · ${note.tasks.length}</span></h3>
    ${note.tasks.length ? `<div class="task-list">${note.tasks.map((task) => taskRow(task, { showStatus: true })).join("")}</div>` : '<div class="empty-state">No future action items were identified.</div>'}
    <div class="dialog-actions"><button class="danger-button" id="deleteProcessedNote" type="button">Delete note</button></div>`;
}

async function openSavedNote(noteId) {
  try {
    switchView("notes");
    await loadProjectsOptions();
    const note = await api(`/api/notes/${noteId}`);
    $("#noteTitle").value = note.title;
    $("#noteDate").value = note.note_date;
    $("#noteProject").value = note.project_id || "";
    $("#noteContent").value = note.content;
    renderProcessedNote(note);
  } catch (error) {
    toast(error.message, true);
  }
}

function resetNoteComposer() {
  $("#noteForm").reset();
  $("#noteDate").value = todayInJohannesburg();
  state.lastProcessedNoteId = null;
  $("#resultTitle").textContent = "Your processed note";
  $("#noteResult").className = "empty-state";
  $("#noteResult").textContent = "Submit notes to generate a summary and extract action items.";
}

$("#noteForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("#processButton");
  if (!$("#noteContent").value.trim()) {
    $("#noteContent").setCustomValidity("Add some note text before processing.");
    $("#noteContent").reportValidity();
    return;
  }
  $("#noteContent").setCustomValidity("");
  button.disabled = true;
  button.classList.add("is-loading");
  $(".button-label", button).textContent = "Analyzing your notes…";
  try {
    const payload = {
      title: $("#noteTitle").value.trim(),
      content: $("#noteContent").value.trim(),
      note_date: $("#noteDate").value,
      project_id: $("#noteProject").value ? Number($("#noteProject").value) : null,
    };
    const note = await api("/api/notes", { method: "POST", body: JSON.stringify(payload) });
    renderProcessedNote(note);
    await loadProjectsOptions();
    toast("Note processed. Review the suggested tasks.");
  } catch (error) {
    toast(error.message, true);
  } finally {
    button.disabled = false;
    button.classList.remove("is-loading");
    $(".button-label", button).textContent = "Process with Gemini";
  }
});

$("#noteResult").addEventListener("click", async (event) => {
  if (!event.target.closest("#deleteProcessedNote") || !state.lastProcessedNoteId) return;
  const id = state.lastProcessedNoteId;
  if (!window.confirm("Delete this note? Its tasks will remain available.")) return;
  try {
    await api(`/api/notes/${id}`, { method: "DELETE" });
    resetNoteComposer();
    toast("Note deleted. Its tasks remain available.");
  } catch (error) {
    toast(error.message, true);
  }
});

$("#askForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = $("#askQuestion").value.trim();
  if (!question) {
    $("#askQuestion").setCustomValidity("Enter a question about your saved notes.");
    $("#askQuestion").reportValidity();
    return;
  }
  $("#askQuestion").setCustomValidity("");

  const button = $("#askButton");
  button.disabled = true;
  button.textContent = "Searching your notes…";
  setLoading($("#askResult"), "Searching your saved notes…");
  try {
    const result = await api("/api/ask", {
      method: "POST",
      body: JSON.stringify({ question }),
    });
    const citations = result.cited_notes || [];
    $("#askResult").className = "ask-result";
    $("#askResult").innerHTML = `
      <p class="ask-answer">${escapeHtml(result.answer)}</p>
      ${citations.length
        ? `<section class="ask-citations"><p class="eyebrow">SOURCE NOTES</p><div class="note-list">${citations.map(noteListItem).join("")}</div></section>`
        : '<p class="section-copy">No supporting note was cited.</p>'}`;
  } catch (error) {
    $("#askResult").className = "empty-state";
    $("#askResult").textContent = "We couldn’t answer that question. Please try again.";
    toast(error.message, true);
  } finally {
    button.disabled = false;
    button.textContent = "Ask your notes";
  }
});

function setTodayLabel() {
  const today = todayInJohannesburg();
  $("#todayLabel").textContent = formatDate(today, { weekday: "long", day: "numeric", month: "long" });
  $("#noteDate").value = today;
}

let searchTimer;
$("#taskSearch").addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadTasks, 180);
});

setTodayLabel();
loadDashboard();
