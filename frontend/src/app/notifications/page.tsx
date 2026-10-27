"use client";

import { useState, useEffect } from "react";
import {
  getNotifications,
  markAsRead,
  Notification,
} from "@/lib/api/notifications";
import { getCurrentUser } from "@/lib/api/me";
import InlineError from "@/components/layout/InlineError";
import { getErrorMessage } from "@/lib/errors";
import { useAddError } from "@/components/layout/ErrorContext";

export default function NotificationsPage() {
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const addError = useAddError();
  const [selectedNotification, setSelectedNotification] =
    useState<Notification | null>(null);

  useEffect(() => {
    fetchNotifications();
  }, []);

  async function fetchNotifications() {
    setLoading(true);
    setLoadError("");
    try {
      const CurrentUser = await getCurrentUser();
      const data = await getNotifications(CurrentUser.user_id);
      setNotifications(data);
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, "Failed to load notifications."));
    } finally {
      setLoading(false);
    }
  }

  async function handleMarkAsRead(notification: Notification) {
    try {
      await markAsRead(notification.notification_id);
      setNotifications((prev) =>
        prev.map((n) =>
          n.notification_id === notification.notification_id
            ? { ...n, read: true }
            : n,
        ),
      );
      setSelectedNotification({ ...notification, read: true });
    } catch {
      addError("Failed to mark notification as read.");
    }
  }

  const filtered = notifications.filter(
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

        {loading ? (
          <p className="text-gray-500 text-sm">Loading...</p>
        ) : loadError ? (
          <InlineError message={loadError} onRetry={fetchNotifications} />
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
      </div>
    </div>
  );
}
