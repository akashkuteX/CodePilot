import * as vscode from "vscode";
import * as path from "node:path";
import * as fs from "node:fs/promises";
import { OpenSourceRequest } from "./types";

// Check whether a path stays inside the workspace.
function isInsideWorkspace(root: string, target: string): boolean {
    const relative = path.relative(root, target);

    return (
        relative !== "" &&
        relative !== ".." &&
        !relative.startsWith(`..${path.sep}`) &&
        !path.isAbsolute(relative)
    );
}

export async function openSource(
    source: OpenSourceRequest
): Promise<void> {

    // Require a single local workspace.
    const folders = vscode.workspace.workspaceFolders;

    if (!folders || folders.length !== 1 ||
        folders[0].uri.scheme !== "file") {
        throw new Error("Open a single local repository first.");
    }

    const root = await fs.realpath(folders[0].uri.fsPath);

    // Reject invalid and absolute paths.
    if (
        typeof source.file_path !== "string" ||
        !source.file_path.trim() ||
        path.isAbsolute(source.file_path) ||
        /^[a-zA-Z]:/.test(source.file_path)
    ) {
        throw new Error("Invalid source path.");
    }

    // Resolve the relative path.
    const target = path.resolve(root, source.file_path);

    if (!isInsideWorkspace(root, target)) {
        throw new Error("Source is outside the workspace.");
    }

    // Resolve symbolic links and validate again.
    const realTarget = await fs.realpath(target);

    if (!isInsideWorkspace(root, realTarget)) {
        throw new Error("Source points outside the workspace.");
    }

    // Validate line numbers.
    if (
        !Number.isSafeInteger(source.start_line) ||
        !Number.isSafeInteger(source.end_line) ||
        source.start_line < 1 ||
        source.end_line < source.start_line
    ) {
        throw new Error("Invalid source line numbers.");
    }

    // Open the source document.
    const document = await vscode.workspace.openTextDocument(
        vscode.Uri.file(realTarget)
    );

    if (source.end_line > document.lineCount) {
        throw new Error("Source lines are outdated. Reindex the repository.");
    }

    // Convert one-based lines to zero-based indices.
    const start = new vscode.Position(source.start_line - 1, 0);

    const end = document.lineAt(source.end_line - 1).range.end;

    const range = new vscode.Range(start, end);

    // Open the editor and highlight the source.
    const editor = await vscode.window.showTextDocument(document);

    editor.selection = new vscode.Selection(start, end);

    editor.revealRange(
        range,
        vscode.TextEditorRevealType.InCenter
    );
}