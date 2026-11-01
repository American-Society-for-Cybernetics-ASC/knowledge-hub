"use client";

import { useAddError } from "@/components/layout/ErrorContext";
import { backendFetch } from "@/lib/api/client";
import { FailedEmail, ReadMailSender } from "@/types/mail";
import DataTable, { type Column } from "@/components/ui/DataTable";
import { usePagedQuery } from "@/hooks/usePagedQuery";
import { Settings } from "@mui/icons-material";
import { Button, Grid, Skeleton, Typography } from "@mui/material";
import { useState } from "react";
import useSWR from "swr";
import MailSenderDialog from "./MailSenderDialog";

export default function Page() {
  return (
    <>
      <Typography variant={"h4"}>Mail</Typography>
      <ProviderForm />
      <Typography variant={"h5"}>Failed Emails</Typography>
      <DeadLetters />
    </>
  );
}

function DeadLetters() {
  // Query the failed emails API
  const query = usePagedQuery<FailedEmail>("/mail/failed", {}, {
    sort: "last_sent",
    order: "desc",
  });
  // Define the cols for the failed emails table
  const columns: Column<FailedEmail>[] = [
    {
      key: "last_sent",
      label: "Last Sent",
      sortable: true,
      render: (email) => new Date(email.last_sent).toISOString(),
    },
    { key: "retries", label: "Retries", render: (email) => email.retries },
    { key: "subject", label: "Subject", render: (email) => email.email.subject },
    { key: "sender", label: "Sender", render: (email) => email.email.sender },
    {
      key: "recipients",
      label: "Recipients",
      render: (email) => email.email.recipients.join("\n"),
    },
  ];

  return (
    <DataTable
      columns={columns}
      query={query}
      rowKey={(email) => email.id}
      emptyMessage="No failed emails."
    />
  );
}

function ProviderForm() {
  const addError = useAddError();
  const { data, mutate } = useSWR<ReadMailSender[]>(
    "/mail/senders",
    backendFetch,
    {
      onError: addError,
    },
  );
  const [sender, setSender] = useState<ReadMailSender | "new" | undefined>(
    undefined,
  );

  if (data === undefined) {
    return <Skeleton sx={{ minHeight: 100 }} />;
  }

  return (
    <>
      {sender !== undefined && (
        <MailSenderDialog
          option={sender}
          isOpen
          onClose={() => setSender(undefined)}
          mutate={mutate}
        />
      )}
      <Grid container sx={{ width: "50%" }}>
        <Grid container direction={"row"} size={12} spacing={5}>
          <Typography variant={"h5"}>Mail Senders</Typography>
          <Button
            title="New"
            variant="contained"
            onClick={() => setSender("new")}
          >
            New
          </Button>
        </Grid>

        <Grid size={12}>
          <DataTable
            rows={data}
            rowKey={(sender) => sender.id}
            columns={[
              {
                key: "name",
                label: "Name",
                sortable: true,
                sortValue: (sender) => sender.name,
                render: (sender) => sender.name,
              },
              {
                key: "description",
                label: "Description",
                sortable: true,
                sortValue: (sender) => sender.description,
                render: (sender) => sender.description,
              },
              {
                key: "provider",
                label: "Provider",
                sortable: true,
                sortValue: (sender) => sender.provider.provider_type,
                render: (sender) => sender.provider.provider_type,
              },
              {
                key: "edit",
                label: "Edit",
                render: (sender) => (
                  <Button
                    title={`Edit mail sender: ${sender.name}`}
                    onClick={() => setSender(sender)}
                  >
                    <Settings />
                  </Button>
                ),
              },
            ]}
          />
        </Grid>
      </Grid>
    </>
  );
}
