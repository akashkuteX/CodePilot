import * as vscode from "vscode";
import { ChatViewProvider } from "./chatViewProvider";


// Initialize the CodePilot extension
export function activate(
    context: vscode.ExtensionContext
): void {

    console.log("CodePilot extension activated");

    // Create the sidebar provider
    const provider = new ChatViewProvider();

    // Register the provider with VS Code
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