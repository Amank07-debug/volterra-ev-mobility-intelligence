"use client";

import useSWR from "swr";
import { apiGet, buildUrl, type Query } from "./api";
import type { Envelope, Pagination } from "./types";

export interface ApiState<T, M> {
  data: T | undefined;
  pagination: Pagination | null;
  meta: M | undefined;
  error: Error | undefined;
  isLoading: boolean;
  /** true while a refetch for new params is in flight and old data is still shown */
  isValidating: boolean;
  retry: () => void;
}

/**
 * Fetch `/api/v1{path}` with SWR. Pass `path = null` to wait (e.g. until meta is loaded).
 * Previous data is kept while new params load so charts dim instead of flashing skeletons.
 */
export function useApi<T, M = Record<string, unknown>>(path: string | null, query?: Query): ApiState<T, M> {
  const key = path ? buildUrl(path, query) : null;
  const { data, error, isLoading, isValidating, mutate } = useSWR<Envelope<T, M>, Error>(key, (url: string) => apiGet<T, M>(url), {
    keepPreviousData: true,
    revalidateOnFocus: false,
    shouldRetryOnError: false,
    dedupingInterval: 60_000,
  });
  return {
    data: data?.data,
    pagination: data?.pagination ?? null,
    meta: data?.meta,
    error,
    isLoading: isLoading || (!data && !error),
    isValidating,
    retry: () => void mutate(),
  };
}
