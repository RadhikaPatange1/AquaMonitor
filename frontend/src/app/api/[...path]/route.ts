import { NextRequest, NextResponse } from "next/server";

const BACKEND_INTERNAL_URL =
  process.env.BACKEND_INTERNAL_URL ?? "http://backend:8000";

async function proxyRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
  method: "GET" | "POST"
): Promise<NextResponse> {
  const { path } = await context.params;
  const targetPath = path.join("/");
  const search = request.nextUrl.search;
  const targetUrl = `${BACKEND_INTERNAL_URL}/api/${targetPath}${search}`;

  try {
    const upstream = await fetch(targetUrl, {
      method,
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    const body = await upstream.arrayBuffer();
    const headers: Record<string, string> = {
      "Content-Type": upstream.headers.get("Content-Type") ?? "application/json",
    };
    const disposition = upstream.headers.get("Content-Disposition");
    if (disposition) {
      headers["Content-Disposition"] = disposition;
    }
    return new NextResponse(body, {
      status: upstream.status,
      headers,
    });
  } catch {
    return NextResponse.json(
      {
        status: "error",
        detail: "Backend service is unreachable from frontend proxy",
      },
      { status: 502 }
    );
  }
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(request, context, "GET");
}

export async function POST(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(request, context, "POST");
}
