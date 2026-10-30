"use client";

import { useAddError } from "@/components/layout/ErrorContext";
import { backendFetch } from "@/lib/api/client";
import { ReadMailSender } from "@/types/mail";
import { NotificationsConfig } from "@/types/notifications";
import {
  Button,
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  Skeleton,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import useSWR from "swr";

export default function Page() {
  return (
    <>
      <Typography variant={"h4"}>Notifications</Typography>
      <Typography variant={"h5"}>Config</Typography>
      <ConfigForm />
    </>
  );
}

function ConfigForm() {
  const addError = useAddError();
  const { data, mutate } = useSWR<NotificationsConfig>(
    "/notifications/config",
    backendFetch,
    {
      onError: addError,
    },
  );

  const { data: emailSenders } = useSWR<ReadMailSender[]>(
    "/mail/senders",
    backendFetch,
    {
      onError: addError,
    },
  );

  const [transactional_email_provider_id, setTransactionalMailProvider] = useState<string | "" | undefined>(
    undefined,
  );
  const [promotional_email_provider_id, setPromotionalMailProvider] = useState<string | "" | undefined>(
    undefined,
  );

  if (data === undefined) {
    return <Skeleton />;
  }
  const dirty: Partial<NotificationsConfig> = {
    transactional_email_provider_id,
    promotional_email_provider_id
  };
  const isDirty = Object.values(dirty).some((p) => p !== undefined);

  const current: NotificationsConfig = {
    transactional_email_provider_id:
      dirty.transactional_email_provider_id === undefined
        ? data.transactional_email_provider_id
        : dirty.transactional_email_provider_id,
      promotional_email_provider_id: dirty.promotional_email_provider_id === undefined
        ? data.promotional_email_provider_id
        : dirty.promotional_email_provider_id,
  };

  function clear() {
    setPromotionalMailProvider(undefined);
    setTransactionalMailProvider(undefined);
  }
  async function handleSubmit() {
    if (isDirty) {
      const body: Partial<NotificationsConfig> = dirty;
      await backendFetch(`/notifications/config`, {
        method: "PATCH",
        body: JSON.stringify(body),
      })
        .then(async () => {
          await mutate();
          clear();
        })
        .catch(addError);
    }
  }

  return (
    <>
      <form id="config-form" action={handleSubmit}>
        <Stack spacing={2}>
        <FormControl fullWidth required>
          <InputLabel id="transactional-email-sender-label">Transactional Email Sender</InputLabel>
          <Select
            labelId="transactional-email-sender-label"
            label="Transactional Email Sender"
            value={current.transactional_email_provider_id || "---"}
            onChange={(e) =>
              setTransactionalMailProvider(e.target.value === "---" ? "" : e.target.value)
            }
          >
            <MenuItem value="---">
              None (notifications will fall through!)
            </MenuItem>
            {(emailSenders || []).map((sender) => (
              <MenuItem key={`sender-option-${sender.id}`} value={sender.id}>
                {sender.name}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
        <FormControl fullWidth required>
          <InputLabel id="promotional-email-sender-label">Promotional Email Sender</InputLabel>
          <Select
            labelId="promotional-email-sender-label"
            label="Promotional Email Sender"
            value={current.promotional_email_provider_id || "---"}
            onChange={(e) =>
              setPromotionalMailProvider(e.target.value === "---" ? "" : e.target.value)
            }
          >
            <MenuItem value="---">
              None (notifications will fall through!)
            </MenuItem>
            {(emailSenders || []).map((sender) => (
              <MenuItem key={`sender-option-${sender.id}`} value={sender.id}>
                {sender.name}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
        <Button
          variant="contained"
          disabled={!isDirty}
          type={"submit"}
          form="config-form"
        >
          Save
        </Button>
        </Stack>
      </form>
    </>
  );
}
