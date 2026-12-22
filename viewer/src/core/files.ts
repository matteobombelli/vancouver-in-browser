/** Was the file simply not there? A tile's pictures can be built later than its shape. (Vite answers a missing file with its index page, other servers with 404.) Then go on without it; anything else is a real error. */
export const absent = (e: unknown) => /Missing KTX|Unexpected token '<'|\b404\b/.test(String(e))
