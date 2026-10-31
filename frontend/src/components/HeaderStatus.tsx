import { useEffect, useState, useSyncExternalStore } from "react";
import { Link } from "react-router-dom";

import { getHealth } from "../services/client";
import { getSettings } from "../services/overview";

type Api = "checking" | "ok" | "down";

const API_LABEL: Record<Api, string> = {
  checking: "API wird geprüft",
  ok: "API verbunden",
  down: "API nicht erreichbar",
};

const listeners = new Set<() => void>();
let round = 0;

export function refreshStatus(): void {
  round += 1;
  for (const listener of listeners) {
    listener();
  }
}

export function updateLabel(value: string | null, now: Date): string {
  if (value === null) {
    return "noch kein Update";
  }
  const stamp = new Date(value);
  const time = stamp.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  if (stamp.toDateString() === now.toDateString()) {
    return `heute ${time}`;
  }
  const date = stamp.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" });
  return `${date} ${time}`;
}

export function HeaderStatus({ linked }: { linked: boolean }) {
  const current = useSyncExternalStore(subscribe, () => round);
  const [api, setApi] = useState<Api>("checking");
  const [lastUpdate, setLastUpdate] = useState<string | null | undefined>(undefined);

  useEffect(() => {
    let active = true;
    getHealth()
      .then((body) => {
        if (active) {
          setApi(body.status === "ok" ? "ok" : "down");
        }
      })
      .catch(() => {
        if (active) {
          setApi("down");
        }
      });
    getSettings()
      .then((settings) => {
        if (active) {
          setLastUpdate(settings.last_update);
        }
      })
      .catch(() => {
        if (active) {
          setLastUpdate(undefined);
        }
      });
    return () => {
      active = false;
    };
  }, [current]);

  const body = (
    <>
      <span className="header-status-dot" aria-hidden="true" />
      <span className="header-status-api" role="status">
        {API_LABEL[api]}
      </span>
      {lastUpdate === undefined ? null : (
        <span>Daten {updateLabel(lastUpdate, new Date())}</span>
      )}
    </>
  );
  const className = `header-status header-status-${api}`;
  return linked ? (
    <Link
      to="/settings/data-update"
      className={className}
      title={`${API_LABEL[api]} · zum Datenupdate`}
    >
      {body}
    </Link>
  ) : (
    <span className={className} title={API_LABEL[api]}>
      {body}
    </span>
  );
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
