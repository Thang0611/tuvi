/** A live process can still be unready. Reject missing or malformed bodies. */
export function isReady(httpStatus: number, body: unknown): boolean {
  return httpStatus === 200 && typeof body === "object" && body !== null &&
    "status" in body && body.status === "ready" && Object.keys(body).length === 1;
}
