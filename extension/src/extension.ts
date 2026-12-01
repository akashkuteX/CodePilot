import * as vscode from "vscode";
import { ChatViewProvider } from "./chatViewProvider";
import { ApiClient } from "./apiClient";
import { InlineCompletionProvider } from "./inlineCompletionProvider";

export function activate(
    context: vscode.ExtensionContext
): void {

    console.log("CodePilot extension activated");

    const apiClient = new ApiClient();

    const provider = new ChatViewProvider(
        context.extensionUri,
        apiClient
    );

    // Register the chat sidebar
    context.subscriptions.push(
        vscode.window.registerWebviewViewProvider(
            ChatViewProvider.viewType,
            provider
        )
    );

    // Register Python inline completion
    context.subscriptions.push(
        vscode.languages.registerInlineCompletionItemProvider(
            {
                language: "python",
                scheme: "file"
            },
            new InlineCompletionProvider(apiClient)
        )
    );
}

export function deactivate(): void {
    console.log("CodePilot extension deactivated");
}