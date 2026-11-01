"use client";

import DataTable from "@/components/ui/DataTable";
import { usePagedQuery } from "@/hooks/usePagedQuery";
import { backendFetch } from "@/lib/api/client";
import {
  TextField,
  Typography,
  Autocomplete,
} from "@mui/material";
import { useEffect, useState } from "react";
import useSWR from "swr";

const SEARCH_DEBOUNCE_MS = 300; // The delay between typing and enacting the search query. 
                                // Lower is more responsive but makes more (perhaps unnecessary) API calls.

interface AuditLog {
  id: number;
  category: string;
  log: string;
  timestamp: string;
}

function formatCategory(category: string) {
  const label = category.replaceAll("_", " ");
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export default function AdminAuditPage() {
  const [before, setBefore] = useState("");
  const [after, setAfter] = useState("");
  const [categories, setCategories] = useState<string[]>([]);
  const [searchText, setSearchText] = useState("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    const timeout = setTimeout(
      () => setSearch(searchText.trim()),
      SEARCH_DEBOUNCE_MS,
    );
    return () => clearTimeout(timeout);
  }, [searchText]);

  const { data: permittedCategories } = useSWR<string[]>(
    "/audit_log/categories",
    backendFetch,
  );
  
  // Query the audit log API
  const query = usePagedQuery<AuditLog>(
    "/audit_log",
    {
      before: before ? new Date(before).toISOString() : undefined,
      after: after ? new Date(after).toISOString() : undefined,
      category: categories,
      search,
    },
    { sort: "timestamp", order: "desc" },
  );

  return (
    <>
      <Typography variant={"h4"}>Audit Log</Typography>
      <div className="flex flex-wrap gap-4 mb-4">
        <TextField
          type="search"
          label="Search"
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
        />
        <Autocomplete
          multiple
          disableCloseOnSelect
          options={permittedCategories ?? []}
          value={categories}
          onChange={(_, value) => setCategories(value)}
          getOptionLabel={formatCategory}
          sx={{ minWidth: 260 }}
          renderInput={(params) => (
            <TextField
              {...params}
              label="Categories"
              placeholder={categories.length ? undefined : "All categories"}
            />
          )}
        />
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
            render: (log) => formatCategory(log.category),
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
