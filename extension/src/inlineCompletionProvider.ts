import * as vscode from "vscode";
import { ApiClient } from "./apiClient";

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

        // Capture the current document version
        const version = document.version;

        // Extract surrounding code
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

        if (token.isCancellationRequested) {
            return [];
        }

        try {
            const result = await this.apiClient.complete(
                prefix,
                suffix
            );

            // Discard outdated suggestions
            if (
                token.isCancellationRequested ||
                document.version !== version
            ) {
                return [];
            }

            if (!result.completion.trim()) {
                return [];
            }

            // Insert completion at the cursor
            const range = new vscode.Range(
                position,
                position
            );

            return [
                new vscode.InlineCompletionItem(
                    result.completion,
                    range
                )
            ];

        } catch (error) {
            console.error(
                "CodePilot completion failed:",
                error
            );

            return [];
        }
    }
}