import { useEffect, useState } from "react";

import { getHealth } from "../services/client";

type Status = "checking" | "ok" | "down";

const labels: Record<Status, string> = {
  checking: "API wird geprüft",
  ok: "API verbunden",
  down: "API nicht erreichbar",
};

export function ApiStatus() {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    let active = true;
    getHealth()
      .then((body) => {
        if (active) {
          setStatus(body.status === "ok" ? "ok" : "down");
        }
      })
      .catch(() => {
        if (active) {
          setStatus("down");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <p className={`status status-${status}`} role="status">
      {labels[status]}
    </p>
  );
}
