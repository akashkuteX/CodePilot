import * as vscode from "vscode";
import { ChatViewProvider } from "./chatViewProvider";
import { ApiClient } from "./apiClient";


// Initialize extension functionality
export function activate(
    context: vscode.ExtensionContext
): void {

    console.log("CodePilot extension activated");

    // Initialize the HTTP client
    const apiClient = new ApiClient();

    // Inject dependencies into the provider
    const provider = new ChatViewProvider(
        context.extensionUri,
        apiClient
    );

    // Register the sidebar provider
    context.subscriptions.push(
        vscode.window.registerWebviewViewProvider(
            ChatViewProvider.viewType,
            provider
        )
    );
}


// Handle extension shutdown
export function deactivate(): void {

    console.log("CodePilot extension deactivated");
}