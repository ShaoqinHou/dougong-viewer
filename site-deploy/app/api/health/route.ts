export async function GET() {
  return Response.json({
    ok: false,
    service: "dougong-static-proof",
    static: true,
    reason: "Live custom generation requires the project Python audit service.",
  });
}
