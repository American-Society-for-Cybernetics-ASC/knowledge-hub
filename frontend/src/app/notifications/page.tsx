"use client";

import { useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import {
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  TablePagination,
} from "@mui/material";
import {
  markAsRead,
  type Notification,
} from "@/lib/api/notifications";
import { getCurrentUser } from "@/lib/api/me";
import { usePagedQuery } from "@/hooks/usePagedQuery";
import InlineError from "@/components/layout/InlineError";
import { getErrorMessage } from "@/lib/errors";
import { useAddError } from "@/components/layout/ErrorContext";

export default function NotificationsPage() {
  const [search, setSearch] = useState("");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { mutate } = useSWRConfig();
  const {
    data: currentUser,
    error: userError,
    isLoading: userLoading,
    mutate: refreshUser,
  } = useSWR("/auth/me", getCurrentUser);
  // Fetch notifications only if the user is logged in
  const query = usePagedQuery<Notification>(
    currentUser ? "/notifications/" : null,
    { user_id: currentUser?.user_id, unread_only: unreadOnly },
    { sort: "created_at", order: "desc" },
  );
  const loading = userLoading || query.isLoading;
  const loadError = userError || query.error;
  const addError = useAddError();
  const [selectedNotification, setSelectedNotification] =
    useState<Notification | null>(null);

  function fetchNotifications() {
    if (userError) {
      void refreshUser();
    } else {
      query.refresh();
    }
  }

  async function handleMarkAsRead(notification: Notification) {
    try {
      await markAsRead(notification.notification_id);
      
      if (unreadOnly && query.rows.length === 1 && query.page > 0) {
        query.setPage(query.page - 1);
      }
      
      void mutate(
        (key) => typeof key === "string" && key.startsWith("/notifications/?"),
        undefined,
        { revalidate: true },
      );
      setSelectedNotification({ ...notification, read: true });
    } catch {
      addError("Failed to mark notification as read.");
    }
  }

  const filtered = query.rows.filter(
    (n) =>
      n.subject.toLowerCase().includes(search.toLowerCase()) ||
      n.message.toLowerCase().includes(search.toLowerCase()),
  );

  if (selectedNotification) {
    return (
      <div className="min-h-screen bg-gray-50 p-8">
        <div className="max-w-2xl mx-auto bg-white rounded-lg shadow p-8">
          <button
            onClick={() => setSelectedNotification(null)}
            className="text-blue-600 hover:underline text-sm mb-4 block"
          >
            ← Back to notifications
          </button>
          <div className="flex items-center justify-between mb-4">
            <h1 className="text-xl font-bold">{selectedNotification.subject}</h1>
            {!selectedNotification.read && (
              <span className="bg-blue-100 text-blue-700 text-xs px-2 py-1 rounded">
                Unread
              </span>
            )}
          </div>
          <hr className="mb-4" />
          <div className="text-gray-700 leading-relaxed space-y-2">
            {selectedNotification.message
              .split(/(\[[^\]]+\]\([^)]+\))/g)
              .map((part, i) => {
                const mdLink = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
                if (mdLink) {
                  const [, text, url] = mdLink;
                  const href = url;
                  return (
                    <span key={i} className="block mt-3">
                      <a
                        href={href}
                        className="inline-block bg-blue-600 text-white text-sm px-4 py-2 rounded hover:bg-blue-700"
                      >
                        {text}
                      </a>
                    </span>
                  );
                }
                return <span key={i} className="whitespace-pre-wrap">{part}</span>;
              })}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 p-8">
      <div className="max-w-2xl mx-auto">
        <h1 className="text-2xl font-bold mb-6">Notifications</h1>

        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search notifications..."
          className="w-full border border-gray-300 rounded px-3 py-2 text-sm mb-4 focus:outline-none focus:ring-2 focus:ring-blue-500"
        />

        <p className="text-xs text-gray-500 mb-4">
          Search applies to the current page.
        </p>
        <div className="flex gap-4 mb-4">
          <FormControl size="small" sx={{ minWidth: 180 }}>
            <InputLabel id="notification-status-label">Read status</InputLabel>
            <Select
              labelId="notification-status-label"
              id="notification-status"
              label="Read status"
              value={unreadOnly ? "unread" : "all"}
              onChange={(event) => setUnreadOnly(event.target.value === "unread")}
            >
              <MenuItem value="all">All notifications</MenuItem>
              <MenuItem value="unread">Unread only</MenuItem>
            </Select>
          </FormControl>
          <FormControl size="small" sx={{ minWidth: 160 }}>
            <InputLabel id="notification-order-label">Date order</InputLabel>
            <Select
              labelId="notification-order-label"
              id="notification-order"
              label="Date order"
              value={query.order}
              onChange={(event) => {
                if (event.target.value !== query.order) query.toggleSort("created_at");
              }}
            >
              <MenuItem value="desc">Newest first</MenuItem>
              <MenuItem value="asc">Oldest first</MenuItem>
            </Select>
          </FormControl>
        </div>

        {loading ? (
          <p className="text-gray-500 text-sm">Loading...</p>
        ) : loadError ? (
          <InlineError
            message={getErrorMessage(loadError, "Failed to load notifications.")}
            onRetry={fetchNotifications}
          />
        ) : filtered.length === 0 ? (
          <p className="text-gray-500 text-sm">No notifications found.</p>
        ) : (
          <div className="space-y-2">
            {filtered.map((notification) => (
              <div
                key={notification.notification_id}
                onClick={() => {
                  setSelectedNotification(notification);
                  if (!notification.read) {
                    handleMarkAsRead(notification);
                  }
                }}
                className={`bg-white rounded-lg shadow p-4 cursor-pointer hover:bg-gray-50 border-l-4 ${
                  notification.read ? "border-gray-200" : "border-blue-500"
                }`}
              >
                <div className="flex items-center justify-between">
                  <p
                    className={`text-sm font-medium ${
                      notification.read ? "text-gray-600" : "text-gray-900"
                    }`}
                  >
                    {notification.subject}
                  </p>
                  {!notification.read && (
                    <span className="bg-blue-100 text-blue-700 text-xs px-2 py-1 rounded ml-2">
                      New
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
        {!loading && !loadError && (
          <TablePagination
            component="div"
            count={query.total}
            page={query.page}
            rowsPerPage={query.rowsPerPage}
            rowsPerPageOptions={[10, 25, 50, 100]}
            onPageChange={(_, page) => query.setPage(page)}
            onRowsPerPageChange={(event) =>
              query.setRowsPerPage(Number(event.target.value))
            }
          />
        )}
      </div>
    </div>
  );
}
