"use client";

import { useState } from "react";
import {
  Box,
  Button,
  Chip,
  FormControl,
  InputLabel,
  MenuItem,
  Paper,
  Select,
} from "@mui/material";
import DataTable from "@/components/ui/DataTable";
import { usePagedQuery } from "@/hooks/usePagedQuery";
import type { PaymentStatus, ReadPayment } from "@/types/payments";
import { formatAmount } from "@/lib/format";

const statusType: Record<PaymentStatus, "success" | "warning" | "error"> =
  {
    succeeded: "success",
    pending: "warning",
    failed: "error",
  };

const formatDate = (iso: string) =>
  new Date(iso).toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });

export default function PaymentLog() {
  const [status, setStatus] = useState<PaymentStatus | "">("");

  const query = usePagedQuery<ReadPayment>(
    "/payments",
    { status },
    { sort: "timestamp", order: "desc" },
  );

  return (
    <Box
      sx={{ maxWidth: 700, display: "flex", flexDirection: "column", gap: 2 }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        <Button variant="contained" onClick={query.refresh}>
          Refresh
        </Button>

        <FormControl size="small" sx={{ minWidth: 160 }}>
          <InputLabel id="payment-status-label">Status</InputLabel>
          <Select<PaymentStatus | "">
            labelId="payment-status-label"
            id="payment-status"
            label="Status"
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <MenuItem value="">All statuses</MenuItem>
            <MenuItem value="pending">Pending</MenuItem>
            <MenuItem value="succeeded">Succeeded</MenuItem>
            <MenuItem value="failed">Failed</MenuItem>
          </Select>
        </FormControl>
      </Box>

      <Paper variant="outlined">
        <DataTable
          query={query}
          rowKey={(payment) => payment.id}
          emptyMessage="No matching payments."
          columns={[
            {
              key: "timestamp",
              label: "Date",
              sortable: true,
              render: (payment) => formatDate(payment.timestamp),
            },
            {
              key: "product",
              label: "Product",
              render: (payment) => payment.product_description,
            },
            {
              key: "amount",
              label: "Amount",
              sortable: true,
              render: (payment) =>
                formatAmount(payment.amount, payment.currency),
            },
            {
              key: "status",
              label: "Status",
              sortable: true,
              render: (payment) => (
                <Chip
                  label={payment.status}
                  size="small"
                  color={statusType[payment.status]}
                  sx={{ textTransform: "capitalize" }}
                />
              ),
            },
          ]}
        />
      </Paper>
    </Box>
  );
}
