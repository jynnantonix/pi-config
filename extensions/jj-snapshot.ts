/**
 * JJ Snapshot Extension
 *
 * Snapshots the working copy at every message boundary (user, assistant, toolResult)
 * so that any point in the session tree can restore code state.
 *
 * When forking or navigating to a different branch point, offers to restore
 * the working copy to the checkpoint closest to that entry.
 */

import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";

/**
 * Snapshot the jj working copy and return the operation ID.
 * Calls `jj util snapshot`, then retrieves the short op ID from evolog.
 * Returns null on any error.
 */
async function snapshotWorkingCopy(pi: ExtensionAPI): Promise<string | null> {
	try {
		await pi.exec("jj", ["util", "snapshot"]);

		const { stdout } = await pi.exec("jj", [
			"evolog",
			"-n",
			"1",
			"-T",
			"self.operation().id().short()",
			"-G",
		]);
		const ref = stdout.trim();
		if (!ref) {
			return null;
		}

		return ref;
	} catch {
		return null;
	}
}

/**
 * Walk up the parent chain from `targetId` to find the nearest ancestor with a
 * recorded checkpoint and offer to restore. Callers must verify `ctx.hasUI`
 * before invoking.
 */
async function tryRestore(
	targetId: string,
	ctx: ExtensionContext,
	pi: ExtensionAPI,
	checkpoints: Map<string, string>,
): Promise<void> {
	let currentId: string | undefined = targetId;

	while (currentId) {
		const ref = checkpoints.get(currentId);
		if (ref) {
			const choice = await ctx.ui.select("Restore code state?", [
				"Yes, restore code to that point",
				"No, keep current code",
			]);

			if (choice?.startsWith("Yes")) {
				await pi.exec("jj", ["op", "restore", ref]);
				ctx.ui.notify(`Code restored to snapshot @ ${ref}`, "info");
			}
			return;
		}

		const entry = ctx.sessionManager.getEntry(currentId);
		currentId = entry?.parentId ?? undefined;
	}

}

export default function (pi: ExtensionAPI) {
	const checkpoints = new Map<string, string>();

	pi.on("message_end", async (event, ctx) => {
		// Snapshot the working copy after every message.
		const ref = await snapshotWorkingCopy(pi);
		if (!ref) return;

		const leaf = ctx.sessionManager.getLeafEntry();
		if (!leaf) return;

		checkpoints.set(leaf.id, ref);
	});

	pi.on("session_before_fork", async (event, ctx) => {
		if (!ctx.hasUI) return;
		await tryRestore(event.entryId, ctx, pi, checkpoints);
	});

	pi.on("session_before_tree", async (event, ctx) => {
		if (!ctx.hasUI) return;
		await tryRestore(event.preparation.targetId, ctx, pi, checkpoints);
	});

	pi.on("session_shutdown", async () => {
		checkpoints.clear();
	});
}
