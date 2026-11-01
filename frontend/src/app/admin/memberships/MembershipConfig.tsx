import { useAddError } from "@/components/layout/ErrorContext";
import { backendFetch } from "@/lib/api/client";
import { MembershipConfig } from "@/types/membership";
import {
  Button,
  FormControlLabel,
  Skeleton,
  Stack,
  Switch,
  TextField,
} from "@mui/material";
import { useState } from "react";
import useSWR from "swr";

export default function MembershipConfigForm() {
  const addError = useAddError();
  const { data, mutate } = useSWR<MembershipConfig>(
    "/membership/config",
    backendFetch,
    { onError: addError },
  );
  const [autoDeactivate, setAutoDeactivate] = useState<boolean>();
  const [afterDays, setAfterDays] = useState<string>();

  if (data === undefined) {
    return <Skeleton />;
  }

  const dirty: Partial<MembershipConfig> = {
    auto_deactivate: autoDeactivate,
    auto_deactivate_after_days:
      afterDays !== undefined && afterDays !== "" ? Number(afterDays) : undefined,
  };
  const isDirty = Object.values(dirty).some((p) => p !== undefined);

  async function handleSubmit() {
    if (isDirty) {
      await backendFetch("/membership/config", {
        method: "PATCH",
        body: JSON.stringify(dirty),
      })
        .then(async () => {
          await mutate();
          setAutoDeactivate(undefined);
          setAfterDays(undefined);
        })
        .catch(addError);
    }
  }

  return (
    <form action={handleSubmit}>
      <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
        <FormControlLabel
          control={
            <Switch
              checked={autoDeactivate ?? data.auto_deactivate}
              onChange={(e) => setAutoDeactivate(e.target.checked)}
            />
          }
          label="Automatically deactivate overdue members"
        />
        <TextField
          size="small"
          type="number"
          label="Grace period (days)"
          value={afterDays ?? data.auto_deactivate_after_days}
          slotProps={{ htmlInput: { min: 0 } }}
          onChange={(e) => setAfterDays(e.target.value)}
        />
        <Button variant="contained" disabled={!isDirty} type="submit">
          Save
        </Button>
      </Stack>
    </form>
  );
}
