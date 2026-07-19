export async function GET() {
  return Response.json(
    {
      ok: false,
      error: "Live custom generation is unavailable on the static proof site.",
      violations: [
        "Run python tools/serve.py from the project to generate and audit custom assemblies.",
      ],
    },
    { status: 503 },
  );
}
