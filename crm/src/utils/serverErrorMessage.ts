/**
 * The message a person should read when a save is refused on the server.
 *
 * A `frappe.throw` reaches frappe-react-sdk with its text in `_server_messages` (a JSON list of JSON objects), while
 * the error's own `message` is only "There was an error." This returns the server's words when there are any.
 */
type FrappeErrorLike = { message?: string; _server_messages?: string; exception?: string } | null | undefined;

const stripHtml = (text: string) => text.replace(/<[^>]*>/g, "").trim();

export const serverErrorMessage = (error: unknown, fallback = "Something went wrong. Please try again."): string => {
	const frappeError = error as FrappeErrorLike;
	try {
		const messages = JSON.parse(frappeError?._server_messages ?? "[]") as string[];
		const texts = messages.map((entry) => {
			const parsed = JSON.parse(entry) as { message?: string } | string;
			return stripHtml(typeof parsed === "string" ? parsed : parsed.message ?? "");
		}).filter(Boolean);
		if (texts.length) return texts.join("\n");
	} catch {
		// not the server's format: fall through to the error's own message
	}
	return frappeError?.message || fallback;
};
