/** Ambient types for the bridge and meters loaded as classic scripts. */
interface PyWebviewApi {
  ready(info: Record<string, unknown>): Promise<boolean> | boolean;
  ping(): Promise<number> | number;
  send(text: string): Promise<Record<string, unknown>>;
  respond(
    interruptId: string,
    approved: boolean,
    digest: string | null,
    reason: string | null,
  ): Promise<Record<string, unknown>>;
  mark(name: string): Promise<boolean> | boolean;
  finish(stats: Record<string, unknown>): Promise<boolean> | boolean;
}

interface Window {
  pywebview?: { api: PyWebviewApi };
  Meters: {
    setPhase(next: string): void;
    phase(): string;
    freeze(ms: number): void;
    collect(): Record<string, unknown>;
    startFrames(): void;
    startPings(ping: () => Promise<unknown> | unknown): void;
    summarize(values: number[]): Record<string, number>;
    round(x: number): number;
  };
  chatBridge: { receive(batch: unknown): void };
  chatPage: {
    configure(settings: Record<string, unknown>): void;
    collectStats(): Record<string, unknown>;
    answered(toolCallId: string, approved: boolean, reason: string | null): void;
    refused(reason: string): void;
    autoReason: string | null;
  };
  __controlRan?: number;
  __pwned?: number;
}

declare module "dompurify" {
  const DOMPurify: { sanitize(dirty: string): string };
  export default DOMPurify;
}

declare module "marked" {
  export class Marked {
    constructor(options?: Record<string, unknown>);
    parse(src: string, options?: Record<string, unknown>): string;
  }
}
