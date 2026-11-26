export function resourceLoadState({ loading, error, loaded, hasData }) {
	if (loading) return "loading";
	if (error) return "error";
	if (!loaded) return "unloaded";
	return hasData ? "ready" : "empty";
}
