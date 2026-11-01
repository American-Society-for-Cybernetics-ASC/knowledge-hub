"use client";

import DataTable from "@/components/ui/DataTable";
import { usePagedQuery } from "@/hooks/usePagedQuery";
import {
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  TextField,
  Typography,
} from "@mui/material";
import { useState } from "react";

interface AuditLog {
  id: number;
  category: string;
  log: string;
  timestamp: string;
}

const CATEGORIES = [
  "mail",
  "payment",
  "auth",
  "membership",
  "mailing_lists",
  "notifications",
];

export default function AdminAuditPage() {
  const [before, setBefore] = useState("");
  const [after, setAfter] = useState("");
  const [category, setCategory] = useState("");
  
  // Query the audit log API
  const query = usePagedQuery<AuditLog>(
    "/audit_log",
    {
      before: before ? new Date(before).toISOString() : undefined,
      after: after ? new Date(after).toISOString() : undefined,
      category,
    },
    { sort: "timestamp", order: "desc" },
  );

  return (
    <>
      <Typography variant={"h4"}>Audit Log</Typography>
      <div className="flex flex-wrap gap-4 mb-4">
        <TextField
          type="datetime-local"
          value={before}
          onChange={(event) => setBefore(event.target.value)}
          label="Before"
          slotProps={{ inputLabel: { shrink: true } }}
        />
        <TextField
          type="datetime-local"
          value={after}
          onChange={(event) => setAfter(event.target.value)}
          label="After"
          slotProps={{ inputLabel: { shrink: true } }}
        />
        <FormControl sx={{ minWidth: 200 }}>
          <InputLabel id="audit-category-label">Category</InputLabel>
          <Select
            labelId="audit-category-label"
            id="audit-category"
            label="Category"
            value={category}
            onChange={(event) => setCategory(event.target.value)}
          >
            <MenuItem value="">All permitted categories</MenuItem>
            {CATEGORIES.map((value) => (
              <MenuItem key={value} value={value}>
                {value}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
      </div>
      <DataTable
        query={query}
        rowKey={(log) => log.id}
        emptyMessage="No matching audit logs."
        columns={[
          {
            key: "category",
            label: "Category",
            sortable: true,
            render: (log) => log.category,
          },
          {
            key: "timestamp",
            label: "Time",
            sortable: true,
            render: (log) => new Date(log.timestamp).toLocaleString(),
          },
          { key: "log", label: "Log", render: (log) => log.log },
        ]}
      />
    </>
  );
}
