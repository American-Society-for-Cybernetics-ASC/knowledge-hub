import { Chip } from "@mui/material";

export default function MemberStatusChip({
  active,
  cancelling,
  dueDate,
}: {
  active: boolean;
  cancelling: boolean;
  dueDate: string;
}) {
  if (!active) {
    return <Chip label="Inactive" color="error" />;
  }

  if (new Date(dueDate) < new Date()) {
    return <Chip label="Overdue" color="warning" />;
  }

  if (cancelling) {
    return <Chip label="Cancelling" color="warning" />;
  }

  return <Chip label="Current" color="success" />;
}
