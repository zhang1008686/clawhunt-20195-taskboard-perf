import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useVirtualizer } from "@tanstack/react-virtual";
import { fetchStats, fetchTags, fetchTasks, TaskFilters, TaskItem, updateTaskStatus } from "./api";

const EMPTY_FILTERS: TaskFilters = { status: "", priority: "", tag: "", q: "" };
const STATUS_OPTIONS: Array<TaskItem["status"]> = ["todo", "in_progress", "blocked", "done"];
const PAGE_SIZE = 50;

function formatDate(value: string | null): string {
  if (!value) return "—";
  return value.slice(0, 10);
}

export default function App() {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<TaskFilters>(EMPTY_FILTERS);
  const [filters, setFilters] = useState<TaskFilters>(EMPTY_FILTERS);
  const [page, setPage] = useState(1);
  const tableWrapRef = useRef<HTMLDivElement>(null);

  const tasksQuery = useQuery({
    queryKey: ["tasks", filters, page],
    queryFn: () => fetchTasks(filters, { page, pageSize: PAGE_SIZE }),
    placeholderData: (previous) => previous,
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
  const total = tasksQuery.data?.total ?? 0;
  const totalPages = tasksQuery.data?.total_pages ?? 1;
  const summary = useMemo(
    () => `${total} tasks · page ${page} / ${totalPages} · ${tasks.length} rows on this page`,
    [total, page, totalPages, tasks.length],
  );

  const rowVirtualizer = useVirtualizer({
    count: tasks.length,
    getScrollElement: () => tableWrapRef.current,
    estimateSize: () => 68,
    overscan: 6,
  });

  useEffect(() => {
    tableWrapRef.current?.scrollTo({ top: 0 });
  }, [page, filters]);

  function applyFilters(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    setFilters({ ...draft });
  }

  function clearFilters() {
    setDraft(EMPTY_FILTERS);
    setFilters(EMPTY_FILTERS);
    setPage(1);
  }

  function goToPage(next: number) {
    setPage(Math.min(totalPages, Math.max(1, next)));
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

        {tasksQuery.isError ? <p className="state error">Could not load tasks.</p> : null}

        <div className="table-wrap" data-testid="table-wrap" ref={tableWrapRef}>
          <div className="table-head table-grid" role="row">
            <span>Task</span>
            <span>Status</span>
            <span>Priority</span>
            <span>Assignee</span>
            <span>Tags</span>
            <span>Created</span>
          </div>
          {tasksQuery.isLoading ? <p className="state">Loading tasks…</p> : null}
          <div className="table-body" style={{ height: `${rowVirtualizer.getTotalSize()}px` }}>
            {rowVirtualizer.getVirtualItems().map((virtualRow) => {
              const task = tasks[virtualRow.index];
              if (!task) return null;
              return (
                <div
                  key={task.id}
                  className="task-row table-grid"
                  role="row"
                  data-task-row
                  data-task-id={task.id}
                  style={{ height: `${virtualRow.size}px`, transform: `translateY(${virtualRow.start}px)` }}
                >
                  <div className="cell-task">
                    <div className="task-title">{task.title}</div>
                    <div className="task-meta">#{task.id} · due {formatDate(task.due_at)}</div>
                  </div>
                  <div>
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
                  </div>
                  <div><span className={`pill priority-${task.priority}`}>{task.priority}</span></div>
                  <div className="truncate">{task.assignee?.name ?? "Unassigned"}</div>
                  <div className="tag-row">
                    {task.tags.map((tag) => (
                      <span className="tag" key={tag.id} style={{ borderColor: tag.color }}>{tag.name}</span>
                    ))}
                  </div>
                  <div>{formatDate(task.created_at)}</div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="pager">
          <span data-testid="page-info">Page {page} of {totalPages}</span>
          <div className="pager-buttons">
            <button type="button" className="ghost" data-testid="page-first" disabled={page <= 1} onClick={() => goToPage(1)}>First</button>
            <button type="button" className="ghost" data-testid="page-prev" disabled={page <= 1} onClick={() => goToPage(page - 1)}>Previous</button>
            <button type="button" data-testid="page-next" disabled={page >= totalPages} onClick={() => goToPage(page + 1)}>Next</button>
            <button type="button" data-testid="page-last" disabled={page >= totalPages} onClick={() => goToPage(totalPages)}>Last</button>
          </div>
        </div>
      </section>
    </main>
  );
}
