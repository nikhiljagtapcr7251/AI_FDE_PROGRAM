import { NextResponse } from "next/server";
import { z } from "zod";
import {
  runModelFallback,
  runRetryScenario,
  type ScenarioEvent,
} from "@/lib/resilience";

const requestSchema = z.object({
  scenario: z.enum(["model-fallback", "tool-retry", "retry-exhaustion"]),
});

export async function POST(request: Request) {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Request body must be valid JSON." }, { status: 400 });
  }

  const parsed = requestSchema.safeParse(body);
  if (!parsed.success) {
    return NextResponse.json(
      { error: "Choose one of the available reliability scenarios." },
      { status: 400 },
    );
  }

  const events: ScenarioEvent[] = [];
  if (parsed.data.scenario === "model-fallback") {
    const result = await runModelFallback(events);
    return NextResponse.json({
      scenario: parsed.data.scenario,
      outcome: "recovered",
      summary: result,
      events,
    });
  }

  const exhausted = parsed.data.scenario === "retry-exhaustion";
  const result = await runRetryScenario(events, exhausted);
  return NextResponse.json({
    scenario: parsed.data.scenario,
    outcome: exhausted ? "degraded" : "recovered",
    summary: result,
    events,
  });
}
