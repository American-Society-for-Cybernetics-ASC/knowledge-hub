import { backendFetch } from "./client";
import type { Page } from "@/types/pagination";

export interface Notification {
  notification_id: number;
  user_id: number;
  subject: string;
  message: string;
  read: boolean;
}

export async function getNotifications(
  userId: number,
  unreadOnly: boolean = false,
  page: number = 0,
  pageSize: number = 25,
): Promise<Page<Notification>> {
  const params = new URLSearchParams({
    user_id: userId.toString(),
    unread_only: unreadOnly.toString(),
    page: String(page),
    page_size: String(pageSize),
  });
  return backendFetch<Page<Notification>>(`/notifications/?${params}`);
}

export async function markAsRead(
  notificationId: number,
): Promise<{ message: string }> {
  return backendFetch<{ message: string }>(
    `/notifications/${notificationId}/read`,
    { method: "PATCH" },
  );
}
