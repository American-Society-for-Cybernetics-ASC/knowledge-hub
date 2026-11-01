"use client";

import { useState } from "react";
import useSWR from "swr";
import { backendFetch } from "@/lib/api/client";
import type { Page } from "@/types/pagination";

// Interface for the result of a paged query
export interface PagedQuery<T> {
  rows: T[];
  total: number;
  isLoading: boolean;
  error: Error | undefined;
  refresh: () => void;
  page: number;
  rowsPerPage: number;
  sort: string;
  order: "asc" | "desc";
  setPage: (page: number) => void;
  setRowsPerPage: (size: number) => void;
  toggleSort: (key: string) => void;
}

// Type for filters used in the query
type FilterValue = string | number | boolean | null | undefined;
type Filters = Record<string, FilterValue | string[]>;

/**
 * Hook for fetching paginated data from an API endpoint.
 * endpoint: The API endpoint to fetch data from.
 * filters: An object containing filter parameters to be sent with the request.
 * defaults: An object containing default sort and order values.
 * Returns an object containing the fetched data, pagination state, and functions to manipulate the query.
 */
export function usePagedQuery<T>(
  endpoint: string | null,
  filters: Filters = {},
  defaults: { sort?: string; order?: "asc" | "desc" } = {},
): PagedQuery<T> {
  const [page, setPage] = useState(0);
  const [rowsPerPage, setSize] = useState(25);
  const [sort, setSort] = useState(defaults.sort ?? "");
  const [order, setOrder] = useState<"asc" | "desc">(
    defaults.order ?? "asc",
  );

  // Create an object to build the query string for the API request
  const params = new URLSearchParams();
  Object.entries(filters)
    .sort(([a], [b]) => a.localeCompare(b))
    .forEach(([key, value]) => {
      if (Array.isArray(value)) {
        [...value].sort().forEach((item) => params.append(key, item));
      } else if (value !== undefined && value !== null && value !== "") {
        params.set(key, String(value));
      } 
    });

  const filterKey = JSON.stringify([endpoint, params.toString()]);
  const [previousFilters, setPreviousFilters] = useState(filterKey);

  // Reset before fetching so new filters never request the previous page
  if (previousFilters !== filterKey) {
    setPreviousFilters(filterKey);
    setPage(0);
  }

  // Determine the current page based on whether the filters have changed,
  // then set the query parameters for the API request
  const currentPage = previousFilters === filterKey ? page : 0;
  params.set("page", String(currentPage));
  params.set("page_size", String(rowsPerPage));
  if (sort) params.set("sort", sort);
  params.set("order", order);

  // Fetch data from API endpoint with the query parameters
  const { data, error, isLoading, mutate } = useSWR<Page<T>, Error>(
    endpoint === null ? null : `${endpoint}?${params}`,
    backendFetch,
  );

  return {
    rows: data?.items ?? [],
    total: data?.total ?? 0,
    isLoading,
    error,
    refresh: () => {
      void mutate();
    },
    page: currentPage,
    rowsPerPage,
    sort,
    order,
    setPage,
    setRowsPerPage: (size) => {
      setSize(size);
      setPage(0);
    },
    toggleSort: (key) => {
      setOrder(key === sort && order === "asc" ? "desc" : "asc");
      setSort(key);
      setPage(0);
    },
  };
}