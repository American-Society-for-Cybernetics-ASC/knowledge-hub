"use client";

import { useState, type Key, type ReactNode } from "react";
import {
  Alert,
  LinearProgress,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TablePagination,
  TableRow,
  TableSortLabel,
} from "@mui/material";
import type { PagedQuery } from "@/hooks/usePagedQuery";

export interface Column<T> {
  key: string;
  label: string;
  sortable?: boolean;
  render: (row: T) => ReactNode;
  sortValue?: (row: T) => string | number | boolean | null | undefined;
}

type Props<T> = {
  columns: Column<T>[];
  rowKey: (row: T) => Key;
  emptyMessage?: string;
} & (
  | { rows: T[]; query?: never }
  | { query: PagedQuery<T>; rows?: never }
);

export default function DataTable<T>({
  columns,
  rowKey,
  rows,
  query,
  emptyMessage = "No results found.",
}: Props<T>) {
  const [localSort, setLocalSort] = useState("");
  const [localOrder, setLocalOrder] = useState<"asc" | "desc">("asc");
  const sort = query?.sort ?? localSort;
  const order = query?.order ?? localOrder;
  let displayed = query?.rows ?? rows ?? [];

  // The server already sorts paged rows. Only sort browser owned rows here.
  const sortValue = columns.find(
    (column) => column.key === localSort,
  )?.sortValue;

  // Sort the displayed rows if no query is provided and a sort value is defined
  if (!query && sortValue) {
    displayed = [...displayed].sort((a, b) => {
      const av = sortValue(a) ?? "";
      const bv = sortValue(b) ?? "";
      const comparison =
        typeof av === "string" && typeof bv === "string"
          ? av.localeCompare(bv)
          : av < bv
            ? -1
            : av > bv
              ? 1
              : 0;

      return localOrder === "asc" ? comparison : -comparison;
    });
  }

  function toggleSort(key: string) {
    if (query) {
      query.toggleSort(key);
    } else {
      setLocalOrder(
        key === localSort && localOrder === "asc" ? "desc" : "asc",
      );
      setLocalSort(key);
    }
  }

  return (
    <>
      {query?.error && (
        <Alert severity="error">{query.error.message}</Alert>
      )}
      {query?.isLoading && (
        <LinearProgress aria-label="Loading rows" />
      )}

      <TableContainer>
        <Table size="small">
          <TableHead>
            <TableRow>
              {columns.map((column) => (
                <TableCell
                  key={column.key}
                  sortDirection={sort === column.key ? order : false}
                >
                  {column.sortable && (query || column.sortValue) ? (
                    <TableSortLabel
                      active={sort === column.key}
                      direction={sort === column.key ? order : "asc"}
                      onClick={() => toggleSort(column.key)}
                    >
                      {column.label}
                    </TableSortLabel>
                  ) : (
                    column.label
                  )}
                </TableCell>
              ))}
            </TableRow>
          </TableHead>

          <TableBody>
            {displayed.map((row) => (
              <TableRow key={rowKey(row)} hover>
                {columns.map((column) => (
                  <TableCell key={column.key}>
                    {column.render(row)}
                  </TableCell>
                ))}
              </TableRow>
            ))}

            {!displayed.length && !query?.isLoading && !query?.error && (
              <TableRow>
                <TableCell colSpan={columns.length} align="center">
                  {emptyMessage}
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </TableContainer>

      {query && !query.isLoading && !query.error && (
        <TablePagination
          component="div"
          count={query.total}
          page={query.page}
          rowsPerPage={query.rowsPerPage}
          rowsPerPageOptions={[10, 25, 50, 100]}
          onPageChange={(_, page) => query.setPage(page)}
          onRowsPerPageChange={(event) =>
            query.setRowsPerPage(Number(event.target.value))
          }
        />
      )}
    </>
  );
}