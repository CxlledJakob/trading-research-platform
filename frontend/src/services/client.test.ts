import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiGet, apiPost } from "./client";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client", () => {
  it("sends a GET to the local API", async () => {
    const fetchMock = vi.fn(
      async () => new Response(JSON.stringify({ status: "ok" }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiGet("/health")).resolves.toEqual({ status: "ok" });
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/health",
      expect.objectContaining({ method: "GET" }),
    );
  });

  it("sends JSON on POST", async () => {
    const fetchMock = vi.fn(
      async () => new Response(JSON.stringify({ run_id: "run-1" }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await apiPost("/backtests", { asset_id: "asset-sie" });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/backtests",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ asset_id: "asset-sie" }),
      }),
    );
  });

  it("raises the HTTP status when the API rejects the call", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("missing", { status: 404, statusText: "Not Found" })),
    );

    await expect(apiGet("/assets/missing")).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
    });
    await expect(apiGet("/assets/missing")).rejects.toBeInstanceOf(ApiError);
  });
});
