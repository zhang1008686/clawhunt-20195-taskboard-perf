export interface TagItem {
  id: number;
  name: string;
  color: string;
}

export interface Assignee {
  id: number;
  name: string;
}

export interface TaskItem {
  id: number;
  title: string;
  description: string;
  status: "todo" | "in_progress" | "blocked" | "done";
  priority: "low" | "medium" | "high" | "urgent";
  assignee: Assignee | null;
  tags: TagItem[];
  created_at: string;
  updated_at: string;
  due_at: string | null;
  estimate_hours: number;
}

export interface TaskListResponse {
  items: TaskItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_more: boolean;
  next_cursor: string | null;
}

export interface TaskFilters {
  status: string;
  priority: string;
  tag: string;
  q: string;
}

export interface StatsResponse {
  total: number;
  by_status: Record<string, number>;
  by_priority: Record<string, number>;
}

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? "";

function buildQuery(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  });
  return search.toString();
}

export async function fetchTasks(
  filters: TaskFilters,
  options: { page: number; pageSize: number },
): Promise<TaskListResponse> {
  const query = buildQuery({
    page: options.page,
    page_size: options.pageSize,
    status: filters.status,
    priority: filters.priority,
    tag: filters.tag,
    q: filters.q,
  });
  const response = await fetch(`${API_BASE}/api/tasks?${query}`);
  if (!response.ok) {
    throw new Error(`tasks request failed: ${response.status}`);
  }
  return response.json();
}

export async function fetchStats(): Promise<StatsResponse> {
  const response = await fetch(`${API_BASE}/api/stats`);
  if (!response.ok) {
    throw new Error(`stats request failed: ${response.status}`);
  }
  return response.json();
}

export async function fetchTags(): Promise<TagItem[]> {
  const response = await fetch(`${API_BASE}/api/tags`);
  if (!response.ok) {
    throw new Error(`tags request failed: ${response.status}`);
  }
  return response.json();
}

export async function updateTaskStatus(id: number, status: TaskItem["status"]): Promise<TaskItem> {
  const response = await fetch(`${API_BASE}/api/tasks/${id}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
  if (!response.ok) {
    throw new Error(`status update failed: ${response.status}`);
  }
  return response.json();
}
