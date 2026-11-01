"use client";

import DataTable from "@/components/ui/DataTable";
import { backendFetch } from "@/lib/api/client";
import { ApplicationSummary } from "@/types/membership";
import { RateReview } from "@mui/icons-material";
import { Button, Skeleton } from "@mui/material";
import { useState } from "react";
import useSWR from "swr";
import UserApplicationModal from "./UserApplicationModal";
import { useAddError } from "@/components/layout/ErrorContext";

export default function ApplicationManagement() {
  const addError = useAddError();
  const [user, setUser] = useState<ApplicationSummary>();
  const { data } = useSWR<ApplicationSummary[]>(
    "/membership/application/admin/summary",
    backendFetch,
    {
      onError: addError,
    },
  );

  if (!data) {
    return <Skeleton />;
  }

  return (
    <>
      {user !== undefined && (
        <UserApplicationModal
          userId={user.user_id}
          userName={user.name || user.email}
          onClose={() => setUser(undefined)}
        ></UserApplicationModal>
      )}
      <DataTable
        rows={data}
        rowKey={(summary) => summary.user_id}
        columns={[
          {
            key: "email",
            label: "Email",
            sortable: true,
            sortValue: (summary) => summary.email,
            render: (summary) => summary.email,
          },
          {
            key: "name",
            label: "Display Name",
            sortable: true,
            sortValue: (summary) => summary.name,
            render: (summary) => summary.name,
          },
          {
            key: "last_application",
            label: "Last Application",
            sortable: true,
            sortValue: (summary) =>
              new Date(summary.last_application).getTime(),
            render: (summary) =>
              new Date(summary.last_application).toLocaleString(),
          },
          {
            key: "review",
            label: "",
            render: (summary) => (
              <Button onClick={() => setUser(summary)}>
                <RateReview />
              </Button>
            ),
          },
        ]}
      />
    </>
  );
}
