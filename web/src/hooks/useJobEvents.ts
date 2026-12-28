import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { JobEvent } from "../types";

export function useJobEvents() {
  const qc = useQueryClient();
  const [connected, setConnected] = useState(false);
  const [liveLogs, setLiveLogs] = useState<JobEvent[]>([]);

  useEffect(() => {
    const es = new EventSource("/api/events/stream");
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);
    es.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data) as JobEvent;
        setLiveLogs((prev) => [parsed, ...prev].slice(0, 120));
        qc.invalidateQueries({ queryKey: ["jobs"] });
        if (
          parsed.status === "COMPLETED" ||
          parsed.status === "SUCCEEDED" ||
          parsed.status === "FAILED"
        ) {
          qc.invalidateQueries({ queryKey: ["projects"] });
          qc.invalidateQueries({ queryKey: ["styles"] });
          qc.invalidateQueries({ queryKey: ["schedules"] });
          qc.invalidateQueries({ queryKey: ["youtube-channels"] });
          qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
          qc.invalidateQueries({ queryKey: ["plans"] });
          qc.invalidateQueries({ queryKey: ["trend-sources"] });
          qc.invalidateQueries({ queryKey: ["trend-briefs"] });
          qc.invalidateQueries({ queryKey: ["trend-items"] });
          if (parsed.project_slug) {
            qc.invalidateQueries({ queryKey: ["project", parsed.project_slug] });
            qc.invalidateQueries({ queryKey: ["seo", parsed.project_slug] });
          }
        }
      } catch {
        // ignore keepalive or malformed chunks
      }
    };
    return () => {
      es.close();
    };
  }, [qc]);

  return { connected, liveLogs };
}
