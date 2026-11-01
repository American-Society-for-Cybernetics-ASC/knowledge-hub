"use client";

import { backendFetch } from "@/lib/api/client";
import {
  Autocomplete,
  Skeleton,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import { useEffect, useState } from "react";
import useSWR from "swr";

const SEARCH_DEBOUNCE_MS = 300; // The delay between typing and enacting the search query. 
                                // Lower is more responsive but makes more (perhaps unnecessary) API calls.

interface AuditLog {
  category: string;
  log: string;
  timestamp: string;
}

function formatCategory(category: string) {
  const label = category.replaceAll("_", " ");
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export default function AdminAuditPage() {
  const [before, setBefore] = useState<string | undefined>();
  const [after, setAfter] = useState<string | undefined>();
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
  )

  const { data, error } = useSWR<AuditLog[]>(
    ["/audit_log", before, after, categories, search],
    ([url, before, after, categories, search]) => {
      const params = new URLSearchParams();
      if (before) {
        const beforeDate = new Date(before as string);
        params.append("before", beforeDate.toISOString());
      }
      if (after) {
        const afterDate = new Date(before as string);
        params.append("after", afterDate.toISOString());
      }
      for (const category of categories as string[]) {
        params.append("category", category);
      }
      if (search) {
        params.append("search", search as string);
      }
      return backendFetch(`${url}?${params}`);
    },
  );

  return (
    <>
      <Typography variant={"h4"}>Audit Log</Typography>
      <form>
        {/* These text fields must not rerender every time we refetch */}
        <Stack
          direction="row"
          spacing={1}
          useFlexGap
          sx={{ flexWrap: "wrap", my: 2 }}
        >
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
            type={"datetime-local"}
            onChange={(e) => setBefore(e.target.value)}
            label="Before"
            slotProps={{ inputLabel: { shrink: true } }}
          ></TextField>
          <TextField
            type={"datetime-local"}
            onChange={(e) => setAfter(e.target.value)}
            label="After"
            slotProps={{ inputLabel: { shrink: true } }}
          ></TextField>
        </Stack>
      </form>
      {data ? <AuditLogTable data={data} /> : <Skeleton />}
    </>
  );
}

function AuditLogTable({ data }: { data: AuditLog[] }) {
  return (
    <Table>
      <TableHead>
        <TableRow>
          <TableCell>Category</TableCell>
          <TableCell>Time</TableCell>
          <TableCell>Log</TableCell>
        </TableRow>
      </TableHead>
      <TableBody>
        {data.map((log, i) => {
          const time = new Date(log.timestamp);
          return (
            <TableRow key={`${log.timestamp}-${i}`}>
              <TableCell>{formatCategory(log.category)}</TableCell>
              <TableCell>{time.toLocaleString()}</TableCell>
              <TableCell>{log.log}</TableCell>
            </TableRow>
          );
        })}
      </TableBody>
    </Table>
  );
}
