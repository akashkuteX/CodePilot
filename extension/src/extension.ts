import * as vscode from "vscode";

import { ChatViewProvider } from "./chatViewProvider";
import { ApiClient, API_KEY_SECRET } from "./apiClient";
import { InlineCompletionProvider } from "./inlineCompletionProvider";

export function activate(
    context: vscode.ExtensionContext
): void {

    console.log("CodePilot extension activated");

    // Inject secure credential storage
    const apiClient = new ApiClient(context.secrets);

    const provider = new ChatViewProvider(
        context.extensionUri,
        apiClient
    );

    // Register the API key configuration command
    context.subscriptions.push(
        vscode.commands.registerCommand(
            "codepilot.setApiKey",
            async () => {

                const apiKey = await vscode.window.showInputBox({
                    title: "CodePilot API Key",
                    prompt: "Enter the API key configured in your backend .env file",
                    password: true,
                    ignoreFocusOut: true,
                    validateInput: (value) => {

                        if (value.trim().length < 32) {
                            return "API key must contain at least 32 characters.";
                        }

                        return undefined;
                    }
                });

                // Preserve existing credentials on cancellation
                if (apiKey === undefined) {
                    return;
                }

                try {

                    // Store credentials securely
                    await context.secrets.store(
                        API_KEY_SECRET,
                        apiKey.trim()
                    );

                    vscode.window.showInformationMessage(
                        "CodePilot API key saved securely."
                    );

                } catch {

                    vscode.window.showErrorMessage(
                        "Unable to save CodePilot API key."
                    );
                }
            }
        )
    );

    // Register the credential removal command
    context.subscriptions.push(
        vscode.commands.registerCommand(
            "codepilot.clearApiKey",
            async () => {

                try {

                    await context.secrets.delete(
                        API_KEY_SECRET
                    );

                    vscode.window.showInformationMessage(
                        "CodePilot API key cleared."
                    );

                } catch {

                    vscode.window.showErrorMessage(
                        "Unable to clear CodePilot API key."
                    );
                }
            }
        )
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