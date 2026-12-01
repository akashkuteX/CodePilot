import * as vscode from "vscode";
import { ApiClient } from "./apiClient";
import { debounce } from "./debounce";

export class InlineCompletionProvider
    implements vscode.InlineCompletionItemProvider {

    constructor(
        private readonly apiClient: ApiClient
    ) {}

    async provideInlineCompletionItems(
        document: vscode.TextDocument,
        position: vscode.Position,
        context: vscode.InlineCompletionContext,
        token: vscode.CancellationToken
    ): Promise<vscode.InlineCompletionItem[]> {

        const version = document.version;

        // Wait until typing stops
        const shouldProceed = await debounce(200, token);

        if (
            !shouldProceed ||
            token.isCancellationRequested ||
            document.version !== version
        ) {
            return [];
        }

        const text = document.getText();
        const offset = document.offsetAt(position);

        const prefix = text.slice(
            Math.max(0, offset - 3000),
            offset
        );

        const suffix = text.slice(
            offset,
            offset + 1000
        );

        const controller = new AbortController();

        // Connect VS Code cancellation to HTTP cancellation
        const subscription =
            token.onCancellationRequested(() => {
                controller.abort();
            });

        try {

            if (token.isCancellationRequested) {
                return [];
            }
            const start = performance.now();

            console.log("[CodePilot] Sending completion request");

            const result = await this.apiClient.complete(
                prefix,
                suffix,
                controller.signal
            );
            console.log("[CodePilot]", {
                requestLatency: performance.now() - start,
                backendLatency: result.total_latency * 1000,
                generationLatency: result.generation_latency * 1000,
                generatedTokens: result.generated_tokens,
                cancelled: token.isCancellationRequested,
                stale: document.version !== version
            });

            // Reject stale suggestions
            if (
                token.isCancellationRequested ||
                document.version !== version
            ) {
                return [];
            }

            if (!result.completion.trim()) {
                return [];
            }

            return [
                new vscode.InlineCompletionItem(
                    result.completion,
                    new vscode.Range(position, position)
                )
            ];

        } catch (error) {

            // Ignore expected cancellation and busy errors
            console.log("[CodePilot] Request failed:", error);
            if (
                token.isCancellationRequested ||
                controller.signal.aborted ||
                (
                    error instanceof Error &&
                    error.message === "Completion service is busy."
                )
            ) {
                return [];
            }

            console.error(
                "CodePilot completion failed:",
                error
            );

            return [];

        } finally {

            // Prevent listener accumulation
            subscription.dispose();
        }
    }
}