import { FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchStats, fetchTags, fetchTasks, TaskFilters, TaskItem, updateTaskStatus } from "./api";

const EMPTY_FILTERS: TaskFilters = { status: "", priority: "", tag: "", q: "" };
const STATUS_OPTIONS: Array<TaskItem["status"]> = ["todo", "in_progress", "blocked", "done"];

function formatDate(value: string | null): string {
  if (!value) return "—";
  return value.slice(0, 10);
}

export default function App() {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<TaskFilters>(EMPTY_FILTERS);
  const [filters, setFilters] = useState<TaskFilters>(EMPTY_FILTERS);

  const tasksQuery = useQuery({
    queryKey: ["tasks", filters],
    queryFn: () => fetchTasks(filters, { page: 1, pageSize: 5000 }),
  });
  const statsQuery = useQuery({ queryKey: ["stats"], queryFn: fetchStats });
  const tagsQuery = useQuery({ queryKey: ["tags"], queryFn: fetchTags });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: TaskItem["status"] }) =>
      updateTaskStatus(id, status),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["tasks"] });
      void queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });

  const tasks = tasksQuery.data?.items ?? [];
  const summary = useMemo(
    () => `${tasksQuery.data?.total ?? 0} tasks · ${tasks.length} rows loaded on this page`,
    [tasksQuery.data, tasks.length],
  );

  function applyFilters(event: FormEvent) {
    event.preventDefault();
    setFilters({ ...draft });
  }

  function clearFilters() {
    setDraft(EMPTY_FILTERS);
    setFilters(EMPTY_FILTERS);
  }

  return (
    <main className="page">
      <header className="hero">
        <div>
          <p className="eyebrow">OPERATIONS / TASKBOARD</p>
          <h1>Task backlog</h1>
          <p className="subtitle">A compact view of a very large backlog.</p>
        </div>
        <div className="stats" data-testid="stats">
          <div><span>Total</span><strong>{statsQuery.data?.total ?? "—"}</strong></div>
          <div><span>In progress</span><strong>{statsQuery.data?.by_status.in_progress ?? "—"}</strong></div>
          <div><span>Blocked</span><strong>{statsQuery.data?.by_status.blocked ?? "—"}</strong></div>
        </div>
      </header>

      <form className="filters" onSubmit={applyFilters}>
        <label>
          Search
          <input
            name="q"
            aria-label="Search tasks"
            placeholder="Title or description"
            value={draft.q}
            onChange={(event) => setDraft({ ...draft, q: event.target.value })}
          />
        </label>
        <label>
          Status
          <select
            name="status"
            aria-label="Filter by status"
            value={draft.status}
            onChange={(event) => setDraft({ ...draft, status: event.target.value })}
          >
            <option value="">All</option>
            {STATUS_OPTIONS.map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        <label>
          Priority
          <select
            name="priority"
            aria-label="Filter by priority"
            value={draft.priority}
            onChange={(event) => setDraft({ ...draft, priority: event.target.value })}
          >
            <option value="">All</option>
            <option value="low">low</option>
            <option value="medium">medium</option>
            <option value="high">high</option>
            <option value="urgent">urgent</option>
          </select>
        </label>
        <label>
          Tag
          <select
            name="tag"
            aria-label="Filter by tag"
            value={draft.tag}
            onChange={(event) => setDraft({ ...draft, tag: event.target.value })}
          >
            <option value="">All</option>
            {tagsQuery.data?.map((tag) => <option key={tag.id} value={tag.name}>{tag.name}</option>)}
          </select>
        </label>
        <div className="filter-actions">
          <button type="submit">Apply</button>
          <button type="button" className="ghost" onClick={clearFilters}>Clear</button>
        </div>
      </form>

      <section className="panel">
        <div className="panel-head">
          <p data-testid="summary">{summary}</p>
          {tasksQuery.isFetching ? <span className="pulse">Refreshing…</span> : null}
        </div>

        {tasksQuery.isLoading ? <p className="state">Loading tasks…</p> : null}
        {tasksQuery.isError ? <p className="state error">Could not load tasks.</p> : null}

        {!tasksQuery.isLoading && !tasksQuery.isError ? (
          <div className="table-wrap" data-testid="table-wrap">
            <table data-testid="task-table">
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Status</th>
                  <th>Priority</th>
                  <th>Assignee</th>
                  <th>Tags</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {tasks.map((task) => (
                  <tr key={task.id} data-task-row data-task-id={task.id}>
                    <td>
                      <div className="task-title">{task.title}</div>
                      <div className="task-meta">#{task.id} · due {formatDate(task.due_at)}</div>
                    </td>
                    <td>
                      <select
                        aria-label={`status-${task.id}`}
                        value={task.status}
                        disabled={statusMutation.isPending}
                        onChange={(event) =>
                          statusMutation.mutate({
                            id: task.id,
                            status: event.target.value as TaskItem["status"],
                          })
                        }
                      >
                        {STATUS_OPTIONS.map((value) => <option key={value} value={value}>{value}</option>)}
                      </select>
                    </td>
                    <td><span className={`pill priority-${task.priority}`}>{task.priority}</span></td>
                    <td>{task.assignee?.name ?? "Unassigned"}</td>
                    <td>
                      <div className="tag-row">
                        {task.tags.map((tag) => (
                          <span className="tag" key={tag.id} style={{ borderColor: tag.color }}>{tag.name}</span>
                        ))}
                      </div>
                    </td>
                    <td>{formatDate(task.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
    </main>
  );
}
