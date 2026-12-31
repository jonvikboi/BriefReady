/** Realtime only invalidates the local view. Every read is authorised by FastAPI. */
export function watch(id: string, refresh: () => void) {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL,
    key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key) return;
  let closed = false,
    dispose: undefined | (() => void);
  void import("@supabase/supabase-js")
    .then(({ createClient }) => {
      if (closed) return;
      const supabase = createClient(url, key, {
        auth: {
          persistSession: false,
          autoRefreshToken: false,
          detectSessionInUrl: false,
        },
      });
      let last = 0;
      const channel = supabase
        .channel("brief-" + id)
        .on("broadcast", { event: "refresh" }, () => {
          if (Date.now() - last > 1000) {
            last = Date.now();
            refresh();
          }
        })
        .subscribe();
      dispose = () => {
        void supabase.removeChannel(channel);
      };
    })
    .catch(() => {
      /* Polling remains active. */
    });
  return () => {
    closed = true;
    dispose?.();
  };
}
