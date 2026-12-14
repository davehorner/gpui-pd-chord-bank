/* tslint:disable */
/* eslint-disable */
/**
 * The `ReadableStreamType` enum.
 *
 * *This API requires the following crate features to be activated: `ReadableStreamType`*
 */

export type ReadableStreamType = "bytes";

export class IntoUnderlyingByteSource {
    private constructor();
    free(): void;
    [Symbol.dispose](): void;
    cancel(): void;
    pull(controller: ReadableByteStreamController): Promise<any>;
    start(controller: ReadableByteStreamController): void;
    readonly autoAllocateChunkSize: number;
    readonly type: ReadableStreamType;
}

export class IntoUnderlyingSink {
    private constructor();
    free(): void;
    [Symbol.dispose](): void;
    abort(reason: any): Promise<any>;
    close(): Promise<any>;
    write(chunk: any): Promise<any>;
}

export class IntoUnderlyingSource {
    private constructor();
    free(): void;
    [Symbol.dispose](): void;
    cancel(): void;
    pull(controller: ReadableStreamDefaultController): Promise<any>;
}

export function configure_library(examples: string, metadata?: string | null): void;

export function configure_mcp(enabled: boolean): void;

export function editor_canvas_focused(): boolean;

export function editor_command(command: string, argument: string): string;

export function editor_control_hit(x: number, y: number): boolean;

export function editor_pointer(phase: number, x: number, y: number, click_count: number): void;

/**
 * Shared control entry for JavaScript hosts of browser editors.
 */
export function mcp_editor_command(workspace: string, action: string, argument: string): string;

export function run(): void;

export type InitInput = RequestInfo | URL | Response | BufferSource | WebAssembly.Module;

export interface InitOutput {
    readonly memory: WebAssembly.Memory;
    readonly configure_library: (a: number, b: number, c: number, d: number, e: number) => void;
    readonly configure_mcp: (a: number) => void;
    readonly editor_canvas_focused: () => number;
    readonly editor_command: (a: number, b: number, c: number, d: number, e: number) => void;
    readonly editor_control_hit: (a: number, b: number) => number;
    readonly editor_pointer: (a: number, b: number, c: number, d: number) => void;
    readonly mcp_editor_command: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
    readonly run: () => void;
    readonly __wbg_intounderlyingbytesource_free: (a: number, b: number) => void;
    readonly __wbg_intounderlyingsink_free: (a: number, b: number) => void;
    readonly __wbg_intounderlyingsource_free: (a: number, b: number) => void;
    readonly intounderlyingbytesource_autoAllocateChunkSize: (a: number) => number;
    readonly intounderlyingbytesource_cancel: (a: number) => void;
    readonly intounderlyingbytesource_pull: (a: number, b: number) => number;
    readonly intounderlyingbytesource_start: (a: number, b: number) => void;
    readonly intounderlyingbytesource_type: (a: number) => number;
    readonly intounderlyingsink_abort: (a: number, b: number) => number;
    readonly intounderlyingsink_close: (a: number) => number;
    readonly intounderlyingsink_write: (a: number, b: number) => number;
    readonly intounderlyingsource_cancel: (a: number) => void;
    readonly intounderlyingsource_pull: (a: number, b: number) => number;
    readonly __wasm_bindgen_func_elem_48085: (a: number, b: number, c: number, d: number) => void;
    readonly __wasm_bindgen_func_elem_13930: (a: number, b: number, c: number, d: number) => void;
    readonly __wasm_bindgen_func_elem_13930_9: (a: number, b: number, c: number, d: number) => void;
    readonly __wasm_bindgen_func_elem_13930_10: (a: number, b: number, c: number, d: number) => void;
    readonly __wasm_bindgen_func_elem_48087: (a: number, b: number, c: number, d: number) => void;
    readonly __wasm_bindgen_func_elem_12827: (a: number, b: number, c: number) => void;
    readonly __wasm_bindgen_func_elem_12827_2: (a: number, b: number, c: number) => void;
    readonly __wasm_bindgen_func_elem_13931: (a: number, b: number, c: number) => void;
    readonly __wasm_bindgen_func_elem_13931_5: (a: number, b: number, c: number) => void;
    readonly __wasm_bindgen_func_elem_12827_6: (a: number, b: number, c: number) => void;
    readonly __wasm_bindgen_func_elem_2319: (a: number, b: number, c: number) => void;
    readonly __wasm_bindgen_func_elem_2319_8: (a: number, b: number, c: number) => void;
    readonly __wasm_bindgen_func_elem_12826: (a: number, b: number) => void;
    readonly __wbindgen_export: (a: number, b: number) => number;
    readonly __wbindgen_export2: (a: number, b: number, c: number, d: number) => number;
    readonly __wbindgen_export3: (a: number) => void;
    readonly __wbindgen_export4: (a: number, b: number, c: number) => void;
    readonly __wbindgen_export5: (a: number, b: number) => void;
    readonly __wbindgen_add_to_stack_pointer: (a: number) => number;
}

export type SyncInitInput = BufferSource | WebAssembly.Module;

/**
 * Instantiates the given `module`, which can either be bytes or
 * a precompiled `WebAssembly.Module`.
 *
 * @param {{ module: SyncInitInput }} module - Passing `SyncInitInput` directly is deprecated.
 *
 * @returns {InitOutput}
 */
export function initSync(module: { module: SyncInitInput } | SyncInitInput): InitOutput;

/**
 * If `module_or_path` is {RequestInfo} or {URL}, makes a request and
 * for everything else, calls `WebAssembly.instantiate` directly.
 *
 * @param {{ module_or_path: InitInput | Promise<InitInput> }} module_or_path - Passing `InitInput` directly is deprecated.
 *
 * @returns {Promise<InitOutput>}
 */
export default function __wbg_init (module_or_path?: { module_or_path: InitInput | Promise<InitInput> } | InitInput | Promise<InitInput>): Promise<InitOutput>;
