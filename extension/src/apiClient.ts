import * as vscode from "vscode";

import {
    QueryRequest,
    HealthResponse,
    IndexResponse,
    SearchResponse,
    ChatResponse,
    CompletionRequest,
    CompletionResponse
} from "./types";

export const API_KEY_SECRET = "codepilot.apiKey";

export class ApiClient {

    constructor(
        private readonly secrets: vscode.SecretStorage,
        private readonly baseUrl: string =
            "http://127.0.0.1:8000"
    ) {}

    // Execute an HTTP request with timeout and error handling
    private async request<T>(
        endpoint: string,
        method: "GET" | "POST" = "GET",
        body?: QueryRequest | CompletionRequest,
        timeout: number = 150000,
        signal?: AbortSignal
    ): Promise<T> {

        const controller = new AbortController();

        // Enforce the request timeout
        const timer = setTimeout(
            () => controller.abort(),
            timeout
        );

        // Forward external cancellation
        const onAbort = () => controller.abort();

        signal?.addEventListener("abort", onAbort);

        if (signal?.aborted) {
            controller.abort();
        }

        try {

            const headers: Record<string, string> = {
                "Content-Type": "application/json"
            };

            // Attach credentials only to protected endpoints
            if (endpoint !== "/health") {

                const apiKey = await this.secrets.get(
                    API_KEY_SECRET
                );

                if (!apiKey) {
                    throw new Error(
                        "API key not configured. Run CodePilot: Set API Key."
                    );
                }

                headers["X-API-Key"] = apiKey;
            }

            const response = await fetch(
                `${this.baseUrl}${endpoint}`,
                {
                    method,
                    headers,
                    body: body
                        ? JSON.stringify(body)
                        : undefined,
                    signal: controller.signal,
                    redirect: "error"
                }
            );

            // Provide actionable authentication errors
            if (response.status === 401) {
                throw new Error(
                    "Invalid API key. Run CodePilot: Set API Key."
                );
            }

            if (!response.ok) {

                const error = await response.json()
                    .catch(() => null) as {
                        detail?: unknown
                    } | null;

                const detail =
                    typeof error?.detail === "string"
                        ? error.detail
                        : `Request failed: HTTP ${response.status}`;

                throw new Error(detail);
            }

            return await response.json() as T;

        } catch (error) {

            if (signal?.aborted) {
                throw new Error("Request cancelled.");
            }

            if (controller.signal.aborted) {
                throw new Error("Request timed out.");
            }

            if (error instanceof TypeError) {
                throw new Error(
                    "Unable to communicate with CodePilot backend."
                );
            }

            throw error;

        } finally {

            // Clean up timers and listeners
            clearTimeout(timer);
            signal?.removeEventListener("abort", onAbort);
        }
    }

    // Check backend availability
    public health(): Promise<HealthResponse> {

        return this.request<HealthResponse>(
            "/health",
            "GET",
            undefined,
            5000
        );
    }

    // Synchronize repository changes
    public index(): Promise<IndexResponse> {

        return this.request<IndexResponse>(
            "/index",
            "POST"
        );
    }

    // Perform semantic code search
    public search(
        query: string,
        topK: number = 5
    ): Promise<SearchResponse> {

        return this.request<SearchResponse>(
            "/search",
            "POST",
            {
                query,
                top_k: topK
            }
        );
    }

    // Ask a repository-aware question
    public chat(
        query: string,
        topK: number = 5
    ): Promise<ChatResponse> {

        return this.request<ChatResponse>(
            "/chat",
            "POST",
            {
                query,
                top_k: topK
            }
        );
    }

    // Generate inline code completion
    public complete(
        prefix: string,
        suffix: string,
        signal?: AbortSignal
    ): Promise<CompletionResponse> {

        return this.request<CompletionResponse>(
            "/complete",
            "POST",
            { prefix, suffix },
            30000,
            signal
        );
    }
}