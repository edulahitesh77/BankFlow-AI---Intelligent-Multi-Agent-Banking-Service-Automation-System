import { useEffect, useState } from 'react';

// A new query, hidden document or unmount cancels both the read and its timer.
export function useVisibleRead(read, query, interval = 3000) {
  const [result, setResult] = useState(null);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let current;
    let timer;
    const stop = () => {
      clearTimeout(timer);
      current?.abort();
      current = null;
    };
    async function refresh() {
      const controller = new AbortController();
      current = controller;
      timer = setTimeout(() => controller.abort(), 12000);
      try {
        const data = await read({ ...query, signal: controller.signal });
        if (current === controller) setResult({ query, data });
      } catch {
        if (current === controller) {
          setResult({ query, error: 'Could not refresh from BankFlow. Check the connection. Retrying automatically.' });
        }
      } finally {
        if (current === controller) {
          clearTimeout(timer);
          timer = setTimeout(refresh, interval);
        }
      }
    }
    const resume = () => {
      stop();
      if (!document.hidden) timer = setTimeout(refresh, query?.search ? 220 : 0);
    };
    document.addEventListener('visibilitychange', resume);
    resume();
    return () => {
      stop();
      document.removeEventListener('visibilitychange', resume);
    };
  }, [read, query, interval, attempt]);
  const shown = result?.query === query ? result : null;
  return { ...shown, loading: !shown, refresh: () => retry(n => n + 1) };
}

export function useRequestList(read, initial = {}) {
  const [query, setQuery] = useState({ search: '', page: 1, page_size: 10, ...initial });
  const { data, loading, error, refresh } = useVisibleRead(read, query);
  const totalPages = data?.total_pages ?? 1;
  useEffect(() => {
    if (data && query.page > totalPages) setQuery({ ...query, page: totalPages });
  }, [data, query, totalPages]);
  return {
    requests: data?.items ?? [], total: data?.total ?? 0, totalPages, loading, error,
    page: query.page, query,
    setFilter: (name, value) => setQuery(q => ({ ...q, [name]: value, page: 1 })),
    loadData: page => page === query.page ? refresh() : setQuery({ ...query, page }),
  };
}
