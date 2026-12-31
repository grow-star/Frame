// Pyodide Bridge — loads the frozen Wood Shake engine into Pyodide and exposes
// browser-side async functions mirroring the old local-server endpoints.
// Serve over HTTP (not file://); browsers block fetch() of adjacent local files otherwise.

// FRAME ANDINT1 (N1): the runtime is served beside the page, in ./pyodide/. There is no other source and no fallback.

const ENGINE_FILES = [
  "core/roof_selection/candidate_display.py",
  "core/roof_selection/candidate_emitters.py",
  "core/roof_selection/candidate_model.py",
  "core/roof_selection/confirmation_builder.py",
  "core/geometry/eagleview_geometry_parser.py",
  "core/geometry/facet_basis.py",
  "appurtenance_types.py",                  // FRAME v106.6g: the appurtenance TYPE table (flashing method + standard base). Loaded BEFORE roof_systems and geometry_core, which both import it; depends on nothing itself
  "core/registry/roof_systems.py",          // FRAME v95: core's roof-system registry (geometry_core looks packages up here)
  "geometry_core.py",
  "roof_systems/wood_shake/wood_shake_geometry.py",   // FRAME v95: the wood-shake profile + valley strategy; registers at import
  "roof_systems/modbit/modbit_geometry.py",           // FRAME v106.4: the MODBIT profile + its valley REFUSAL; registers at import
  "roof_systems/modbit/modbit_scope_expansion.py",    // FRAME v106.4: MODBIT's scope engine (one field SQ line); asked for, never imported by core
  "module1_m2interface.py",
  "core/roof_selection/module1_selected_valley_handoff.py",
  "module1_service.py",
  "module2_assembly.py",
  "roof_systems/wood_shake/module2_scope_expansion.py",
  "core/contracts/scope_contract.py",
  "core/contracts/project_config.py",       // FRAME ARC-03a: the versioned ProjectConfig + THE material resolver (imports roof_systems, listed above)
  "core/roof_selection/notch_candidate_emitter.py",
  "core/geometry/transition_enumerator.py",
  "transition_events.py",
  "workbench_diagram_data.py",
  "core/geometry/workbench_roof_layout.py",
  "workbench_seam.py",
  // Carrier / comparison engine (Build A — page 3 live comparison). Additive load only;
  // these files are byte-identical to the frozen engine.
  "shared_category_registry.py",
  "roof_systems/wood_shake/wood_shake_categories.py",   // FRAME v97: the category ids wood_shake OWNS; imported by the boot helper
  "roof_systems/wood_shake/wood_shake_content.py",    // FRAME v101: the package's words (labels, carrier vocabulary, repair entries, report text); imported by wood_shake_categories
  "roof_systems/modbit/modbit_categories.py",         // FRAME v106.4: the category ids modbit OWNS; imported by the boot helper
  "roof_systems/modbit/modbit_content.py",            // FRAME v106.4: modbit's words (label + carrier vocabulary; it declares NO report text — see its docstring); imported by modbit_categories
  "core/registry/package_content.py",                  // FRAME v101: core reads a package's words here, at call time (never imports the package)
  "installed_packages.py",                             // FRAME ARC-05a: THE composition root — the ONE module outside roof_systems/ that names the installed packages; the helper below and every engine entry register them through it
  "module3_keying.py",
  "operation_dimension.py",
  "module3_comparison_oracle.py",
  "comparison_caller.py",
  "core/carrier/carrier_parser.py",          // v60: manual_carrier_entry imports consolidate_RR from here.
                                //      MUST load BEFORE manual_carrier_entry or the report dies with
                                //      ModuleNotFoundError at module-load time. Its only dependency is
                                //      shared_category_registry, already loaded above.
  "pipe_jack_size_verification.py",          // FRAME AP-04b r1b (C1): imported by manual_carrier_entry and comparison_caller — MUST load before them
  "manual_carrier_entry.py",
  "core/contracts/workflow_contract.py",   // FRAME ARC-07a: the headless workflow contract (pure; imports no engine module)
  "workflow_nodes.py",                     // FRAME ARC-07a: quick estimate / repair analysis / carrier comparison as compositions of the nodes above; no page calls it yet (browser routing is ARC-09)
  // Module 3 report engine (page 4). Additive load only; byte-identical to the frozen engine.
  "scope_argument_builder.py",
  "core/comparison/argument_caller.py",
  "repair_logic_library.py",
  "module3_render_engine.py",
  "module3_report_renderer.py",
  "core/reporting/module3_language_guard.py",
  "module3_caller.py",
  "category_display_names.py",
  "category_surfaces.py",   // FRAME ARC-06a (B3): the pages' category surfaces, from the registry (categorySurfaces)
  "core/reporting/report_diagram_svg.py",
  // Layer A: raw carrier-estimate text -> structured header + line items (page 3 prefill).
  "carrier_layer_a.py",
  "appurtenance_review.py",
];

// FRAME ANDLOAD1 C — ONE VERSION OF THE ENGINE, OR NONE. The hashes and roof systems below are generated from ENGINE_FILES and the live registry
// (never typed). The files are hashed inside the runtime before any of them is imported, so a stale, mixed or wrong download stops here, on
// every page. This list is a check only: the pages still ask the registry itself which roof systems exist.
// FRAME ANDINT1 (N1/N6): the block also names the release and holds the hash of every runtime file. Nothing in it can hash this file; the pages do that.
// BEGIN GENERATED ENGINE_IDENTITY (tools/engine_identity.py --write; never edit by hand)
const ENGINE_IDENTITY = {
  "release": "109657303195cab8ad602b77d84fde6bbce01bc3462b275b4a8d167843e9c35c",
  "files": {
    "core/roof_selection/candidate_display.py": "662a0bdc760137b1bf8668853860e3eb68241f2dd45f1397890deef45c637181",
    "core/roof_selection/candidate_emitters.py": "6bc351a809d8f7bd36b4e10833568abfcc8c06831253e47077b0295c5c6f5940",
    "core/roof_selection/candidate_model.py": "164311886708f8c056d2d5074dbb26e2fa62485a0bfde9b8ea449aaaa8e0d8eb",
    "core/roof_selection/confirmation_builder.py": "0718cacf1edad3c8404a005dd04b23c55c9dfe109576cbe20539315843be018a",
    "core/geometry/eagleview_geometry_parser.py": "0a560ebec7257bbf5a3ff7bac4dc56d77ee50e6ddd13681968ba8588da4f8a6b",
    "core/geometry/facet_basis.py": "278419399b3e6479b4991c4979c3b85e0e1f063e4804857f1f0325ddf99b7693",
    "appurtenance_types.py": "06d9025c44de92af9df27d3aea6a0b3e6f81e705657d274b28025e5f5ab6cbdb",
    "core/registry/roof_systems.py": "ce9b4c9330531b0db057c0517dc9fe48bb51a9f2f752f7daaec34ce8bbcb0570",
    "geometry_core.py": "0fed93d30ac98ca28129791626bf1d42a32125fb1436ae58cfeb66e5ca2ec7a9",
    "roof_systems/wood_shake/wood_shake_geometry.py": "b9f2b29c7c41b7ccf4ee5855f4dcf5910f4b715d798e8108714dd4f86c4fd9ad",
    "roof_systems/modbit/modbit_geometry.py": "e517e4970e58b026a97f8cf91c96cf56c8221818db9ec85941cc9a7a9a338fb0",
    "roof_systems/modbit/modbit_scope_expansion.py": "b71f600bf3812d8d061450c4322a2dba4330b6e2c8b71c83b4ab0784f5ab372a",
    "module1_m2interface.py": "6cc7c8665a776271ae7144cde3aae0cfbf4aaf08c442168c12edba1dd3808152",
    "core/roof_selection/module1_selected_valley_handoff.py": "eed3acacfc7227ede33f3057d426bfc46bddc09604757e0fe9a33da812dc7750",
    "module1_service.py": "87d799abc52004bfaac23b593f66c08935f3534c73812ceabc5d03170e9fcaa7",
    "module2_assembly.py": "764dfb2e25e592843e86d84b115bb4e7a5c0e7a394fb4bbc2685b48a40d1d69a",
    "roof_systems/wood_shake/module2_scope_expansion.py": "916cea002f254b989ff46ad56cee1c66a86ee37a0bbf1d63dcb755f91140e4c6",
    "core/contracts/scope_contract.py": "ee00309feb353c80c03b4420b541930e78bb022241464777b1cfb55be0f082f5",
    "core/contracts/project_config.py": "d002d0d6f9038e6ae3242fb033297d945ef5d2b8aa8ff93c84805388e4500a4a",
    "core/roof_selection/notch_candidate_emitter.py": "6c572f7761888435aa724ac3620308ff44a7eab01d75786c610b6069ab85829a",
    "core/geometry/transition_enumerator.py": "2dc420afd3794ea529b878fc781db8243864d03077346cc650f9d72cd38a4ea7",
    "transition_events.py": "1c80dc4e6c8bf13be64b01c67bbb49596feb1a0100adad243f38bff64f7cee4c",
    "workbench_diagram_data.py": "e99a5c80b07b55262133a74847c37f9988fd8fb6c9c26a3e4127951a63a1fb13",
    "core/geometry/workbench_roof_layout.py": "0955b5af6c727414c367a3f46916e3c6954b5725295426dcec336b81d026c782",
    "workbench_seam.py": "7b2424e2bf59d932dfc7c622bb1dc6c1fe345eff3d127067a06705c3e7db2e4a",
    "shared_category_registry.py": "09cee6f7d34df11cd4bad778577ce44dc2e5084aacb408c560adf2299a5ba9b7",
    "roof_systems/wood_shake/wood_shake_categories.py": "820f93e39075767c397cf20704d6756f87374778e5f6fa30b4ea1cd373bcaf31",
    "roof_systems/wood_shake/wood_shake_content.py": "c9ac2e112efed33002175e1d4dd34809e09488b3fb6169cae8895fcfd101cc87",
    "roof_systems/modbit/modbit_categories.py": "5adcd0bfcfbafeb1de12862425ca4150d815c5304303925b0218dceadddd8633",
    "roof_systems/modbit/modbit_content.py": "69f900b08df0670a2b49436a14e4461471269160c20658330e1da402ccd40586",
    "core/registry/package_content.py": "9ed36360fa52bef3da259b5e5b551ed50d6d4ce50854cf54529f21495430d045",
    "installed_packages.py": "6e54ab3bb22be368f05f24ab452ad09823224f6364db288b394612917f2c543e",
    "module3_keying.py": "7838f5d538f96f4a6e37cc1f53203421a0b1489834db7781d2a166565afda332",
    "operation_dimension.py": "3c67b7a7d8c60e969ad6341496d9534c191731a52abeb78665eb54cbf8bb944c",
    "module3_comparison_oracle.py": "f776deba06f32a9110a9a80df5bc7ee57bedf1dfaa9d4322d8cb8fda0204f9df",
    "comparison_caller.py": "3168012507b97bfd803239fc6c08f77f2db16eb8e046a0e5779831cdbec6458d",
    "core/carrier/carrier_parser.py": "58097cf51c6b14e1b3f3991787b6a24c64b5e268540513994b711cb96e8b5b42",
    "pipe_jack_size_verification.py": "48ca79ba8ca5a0973027f20ed00d0dda4112fe84442e651bffc94c738a1f389a",
    "manual_carrier_entry.py": "5ef0da92971c3dabddb389ca6a20936ba1693326f74e722374bedaa812b4e54f",
    "core/contracts/workflow_contract.py": "b7724414a6ce47a331ae943a1584956d898eaa9044b4dc838270b1817e7f0628",
    "workflow_nodes.py": "934dd6407a180ce71b5064bd7e44423930ca0f6c5447447a40454c3906d9098e",
    "scope_argument_builder.py": "627ba24ebdfd886ca02fec96f4d3df20069cc90876110b6c2d3974b155f9d9d6",
    "core/comparison/argument_caller.py": "28973ea7bb2f6aaa7984615a7b6a9b5f2d36fd894e8fd568d233d0c30b653371",
    "repair_logic_library.py": "7b1af0dfb236e62928de57e6bd4528bdf1b339feb06519133404db6286948a9b",
    "module3_render_engine.py": "fd6e7c7881e805c5b995da84953a7cab44ad0a11e68b4880ce049c28d78eede9",
    "module3_report_renderer.py": "f16950ae85ccfcf3d6b15ea9f06516b8e8ed38de73663dc60080cd82b73673c8",
    "core/reporting/module3_language_guard.py": "a0acba6c43652811ebde0a88fb13c052119924700cc9526e390f9d335fb4b71d",
    "module3_caller.py": "eefeb9a62dc92ecc77e6665129b98999a6ca294da6663c694cf24d84ac253f5b",
    "category_display_names.py": "9ac66e3449a323e1f48da9de1a41247c41f75e86e598c963f17aa8ff671a8e3c",
    "category_surfaces.py": "18264247d92c073c5f3a7f880b023711874e930b1d69072813ee47ee1a57a842",
    "core/reporting/report_diagram_svg.py": "1b2a985bd6d67f68080eeeab105d60a6a2618afa1e479a1f7ba15f380282f271",
    "carrier_layer_a.py": "dee178017f7fbfbbd2532d532e5ff8a4068fb46431b67c22d8eaa28532f55100",
    "appurtenance_review.py": "b53b00790e37606a9fb5fdfe79068fdde2a089dfee3af8fd6f48a50d244abe07",
  },
  "runtime": {
    "contourpy-1.3.1-cp313-cp313-pyodide_2025_0_wasm32.whl": "0ae34ad80db2785ed3287fbc2b12a13a28421468323a14199fc4b79276193ba2",
    "cycler-0.12.1-py3-none-any.whl": "60140c464c2871fe5f5fd1a5af60e6fa62afb6a45f21e461400ec9e233cb0067",
    "fonttools-4.56.0-py3-none-any.whl": "83b9708f6441f6a0f2af6335bb8e069770e541e7b01854807ca550f26fe727ed",
    "kiwisolver-1.4.8-cp313-cp313-pyodide_2025_0_wasm32.whl": "1fa28ace818eca90ba628f4644f4481b161112519b166436822d0089b1c73b04",
    "matplotlib-3.8.4-cp313-cp313-pyodide_2025_0_wasm32.whl": "73997b57b08e1f642f262fa20e426794abd8c0a156780b80bea21207e858d10a",
    "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl": "467a88e8c79f9e10c8e7052bcc32dd12d44d51098beb3b8f970e1cfc965c6757",
    "package.json": "ed720d273e2e76e65a16fb04275eb11791a0dc44c45eb9f1f4fd2a26a9ebff73",
    "packaging-24.2-py3-none-any.whl": "c0d9d97a17f70142e435a5c0ccbdb57f209823e325b0ce4893ceca8c36afe2b2",
    "pillow-11.2.1-cp313-cp313-pyodide_2025_0_wasm32.whl": "426001442cb5ae22937e2eb7844c0a004c2e17daa8115de860e33d281da96a62",
    "pyodide-lock.json": "6c6ba6e257a75193fc935a456963b0bfd3f9f4e307c52378b030e25b0b968227",
    "pyodide.asm.js": "da195d86c80caece821124dcd4f049e6465a7a73797f1b2b4147283e445d02a2",
    "pyodide.asm.wasm": "4ee3dc1deab639b454fdc6683651b4cf6c86fc587072e4f7b6c8eaed777d9db6",
    "pyodide.js": "564b1acbfeb07eda9ba849ee0a0ed1eb8587aab62d9f18082ed905ed36432384",
    "pyodide.js.map": "390643af5a4d17df06164b1dfba52bcdbfca2a3587211904e95cb2e7976d185e",
    "pyodide.mjs": "e056e624b55134dd4723130594c4cb0f6cb7ed8d331a5653929a00fe0784469c",
    "pyodide.mjs.map": "41ea350a0abf69bd7481a61fb532637b95b7f27d88a2d9aeef9328f0858134c4",
    "pyparsing-3.2.1-py3-none-any.whl": "49fe027c3f845d2565591edd3e25ea951a6e785e37a2486c1fd3896a45e37b79",
    "python_dateutil-2.9.0.post0-py2.py3-none-any.whl": "9792745fdfff19fe681a2d2ccd1b72de71650d4b09151567ff85fb266ca86291",
    "python_stdlib.zip": "1cc90fccf52e5145bd1bd3ef3540f5e1dd8bf17c5fc66c3e037802ef06ea62af",
    "pytz-2025.2-py2.py3-none-any.whl": "4a449e011aa4eacfa58b6c06cd4db6581cf86f62d4caa320b8c30e54f4a1accb",
    "six-1.17.0-py2.py3-none-any.whl": "f213e36bbaae4640f256c86a6626e9122ce2b02b8b02e88a82053d0e4c50c02a",
  },
  "roof_systems": [
    {"system_id": "modbit", "label": "Modified bitumen field", "profile": {"settings": {"application": {"nullable": true, "choices": ["TORCH", "COLD_ADHESIVE", "HOT_MOPPED", "SELF_ADHERING"]}}, "presets": {}}},
    {"system_id": "wood_shake", "label": "Wood shake field", "profile": {"settings": {"exposure_in": {"nullable": false, "choices": null}, "length_in": {"nullable": false, "choices": null}, "thickness": {"nullable": false, "choices": null}, "width_in": {"nullable": false, "choices": null}}, "presets": {"standard_24in_heavy": {"label": "Standard preset (not field-measured): 7 in width, 10 in exposure, 24 in length, 3/4 heavy", "settings": {"exposure_in": 10.0, "length_in": 24.0, "thickness": "3/4", "width_in": 7.0}}}}},
  ],
};
// END GENERATED ENGINE_IDENTITY

function identityError(asset, message) {
  const error = new Error(message + " Nothing was calculated.");
  error.engineLoad = true; error.step = 3; error.stepLabel = "engine files"; error.asset = asset || "";
  return error;
}

async function checkEngineFiles(pyodide) {
  const listed = Object.keys(ENGINE_IDENTITY.files);
  let wrong = ENGINE_FILES.filter((name) => !listed.includes(name)).concat(listed.filter((name) => !ENGINE_FILES.includes(name)));
  if (!wrong.length) {
    pyodide.globals.set("_frame_identity_json", JSON.stringify(ENGINE_IDENTITY.files));
    try {
      wrong = JSON.parse(await pyodide.runPythonAsync(`
def _frame_wrong_files(expected_json):
    import hashlib, json
    wrong = []
    for path, want in json.loads(expected_json).items():
        with open(path.split("/")[-1], "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != want:
                wrong.append(path)
    return json.dumps(wrong)
_frame_wrong_files(_frame_identity_json)
`));
    } finally { pyodide.globals.delete("_frame_identity_json"); }
  }
  const first = wrong.length ? wrong[0].split("/").pop() : "";
  if (wrong.length) throw identityError(first, `The engine files do not match this version of the app (${first}${wrong.length > 1 ? " and " + (wrong.length - 1) + " more" : ""}).`);
}

let pyodideInstance = null;
let readyPromise = null;

// FRAME ANDINT1 (N1/N6) — THE CALLER SAYS WHICH RELEASE IT BELONGS TO, OR NOTHING RUNS. A page or worker left from another version loads this file
// by the same address, so an address proves nothing. Every load and every call is refused until the caller has named this very release.
export const RELEASE = ENGINE_IDENTITY.release;
let openedBase = null;                        // the address of the page's folder; the engine and runtime files are read from there and nowhere else
export function openRelease(caller) {
  if (!caller || caller.release !== RELEASE) {
    throw identityError("pyodide_bridge.js", "This page and the calculation engine are from different versions of the app. Reload this page.");
  }
  openedBase = new URL("./", caller.base).href;
}
const atBase = (path) => new URL(path, openedBase).href;
function identityGap() {
  return openedBase ? null : identityError("pyodide_bridge.js", "This page is from another version of the app. Reload this page.");
}

// FRAME ANDLOAD1 A — A FAILED LOAD SAYS WHERE, AND CAN BE TRIED AGAIN. The load has four steps. Every failure is an Error carrying .engineLoad,
// .step and .asset. ready() keeps its promise, failed or not, exactly as before, so no page starts a second load by accident; only
// retryEngine() starts over, with a new runtime and every engine file requested again. Nothing from an abandoned attempt is used.
const PYODIDE_VERSION = "0.28.0";
const LOAD_STEPS = ["the runtime", "calculation packages", "engine files", "starting the engine"];
const FILES_AT_ONCE = 6;
let loadAttempt = null;                       // the attempt in progress or finished last: { stop }
let loadProgress = { state: "idle", step: 0, steps: LOAD_STEPS.length, label: "", done: 0, total: 0, startedAt: 0, changedAt: 0, stepMs: {} };
const progressListeners = new Set();

function tellProgress(change) {
  loadProgress = Object.assign({}, loadProgress, change, { changedAt: Date.now() });
  for (const listener of progressListeners) { try { listener(loadProgress); } catch (_e) {} }
}

// listener({state: idle|loading|ready|failed, step, steps, label, done, total, startedAt, changedAt, stepMs}) -> a function that stops it
export function onEngineProgress(listener) {
  progressListeners.add(listener);
  listener(loadProgress);
  return () => progressListeners.delete(listener);
}

async function sha256Hex(bytes) {
  if (!(globalThis.crypto && crypto.subtle)) throw identityError("", "This address is not a secure (https) address, so the app files cannot be checked.");
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)), (b) => b.toString(16).padStart(2, "0")).join("");
}

// The bytes of one runtime file, only if they are this release's. An old copy in the browser's cache is replaced once; then it is a failure.
async function runtimeBytes(name, attempt) {
  const want = ENGINE_IDENTITY.runtime[name];
  if (!want) throw loadError(1, name, `The runtime asked for ${name}, which this version does not include`);
  for (const cache of attempt.fresh ? ["reload"] : ["default", "reload"]) {
    let bytes;
    try {
      const response = await attempt.fetch(atBase("pyodide/" + name), { cache, signal: attempt.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      bytes = await response.arrayBuffer();
    } catch (error) { throw loadError(loadProgress.step || 1, name, `The runtime file ${name} did not arrive (${(error && error.message) || error})`); }
    if (await sha256Hex(bytes) === want) return bytes;
  }
  const error = identityError(name, `The runtime file ${name} does not match this version of the app.`);
  error.step = loadProgress.step || 1; error.stepLabel = LOAD_STEPS[error.step - 1];
  throw error;
}

// While a load runs, whatever the runtime itself asks for goes through runtimeBytes. The runtime only logs a file that did not arrive, or waits for it
// for ever, so the attempt is failed here, at once and by name.
function guardFetch(attempt) {
  const plain = attempt.fetch, folder = atBase("pyodide/");
  const guarded = (input, init) => {
    const address = new URL(typeof input === "string" || input instanceof URL ? input : input.url, openedBase).href;
    if (!address.startsWith(folder)) return plain(input, init);
    const name = address.slice(folder.length).split(/[?#]/)[0];
    const answer = runtimeBytes(name, attempt).then((bytes) => new Response(bytes, { status: 200,
      headers: { "Content-Type": name.endsWith(".wasm") ? "application/wasm" : name.endsWith(".json") ? "application/json" : "application/octet-stream" } }));
    return new Promise((resolve) => { answer.then(resolve, attempt.fail); });                // a failed attempt simply goes quiet; it is already over
  };
  globalThis.fetch = guarded;
  return () => { if (globalThis.fetch === guarded) globalThis.fetch = plain; };
}

function loadError(step, asset, message) {
  const error = new Error(message);
  error.engineLoad = true; error.step = step; error.stepLabel = LOAD_STEPS[step - 1]; error.asset = asset || "";
  return error;
}

// The runtime's own two scripts, run from bytes already checked. A page adds a script tag; page 2's worker has no document and uses importScripts.
async function runRuntimeScript(name, globalName, attempt) {
  if (typeof globalThis[globalName] === "function") return;                                 // from an earlier attempt of this same page, checked then
  const bytes = await runtimeBytes(name, attempt);
  if (attempt.signal.aborted) throw loadError(1, "", "This load was replaced by a newer one");
  const address = URL.createObjectURL(new Blob([bytes], { type: "text/javascript" }));
  try {
    if (typeof document === "undefined") importScripts(address);
    else await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = address;
      script.onload = resolve;
      script.onerror = () => reject(loadError(1, name, `The runtime file ${name} could not be started`));
      document.head.appendChild(script);
    });
  } finally { URL.revokeObjectURL(address); }
  if (typeof globalThis[globalName] !== "function") throw loadError(1, name, `The runtime file ${name} could not be started`);
}

async function fetchText(path, signal) {
  const response = await fetch(atBase(path), { cache: "no-store", signal });
  if (!response.ok) throw new Error(`Failed to fetch ${path}: HTTP ${response.status}`);
  return response.text();
}

// Every file is in hand before the first one is written, so a broken download never leaves part of an engine behind.
async function loadEngineFiles(pyodide, signal, onFile = () => {}) {
  const texts = new Map();
  const waiting = ENGINE_FILES.slice();
  async function take() {
    while (waiting.length) {
      const filename = waiting.shift();
      try { texts.set(filename, await fetchText(filename, signal)); }
      catch (error) {
        waiting.length = 0;
        const name = filename.split('/').pop();
        throw loadError(3, name, `The engine file ${name} did not arrive (${String(error.message).split(filename).join(name)})`);
      }
      onFile(texts.size);
    }
  }
  await Promise.all(Array.from({ length: FILES_AT_ONCE }, take));
  for (const filename of ENGINE_FILES) pyodide.FS.writeFile(filename.split('/').pop(), texts.get(filename));
}

// loadPackage only logs a package that did not arrive, so the packages are imported here, where the missing one can be named.
async function loadCalculationPackages(pyodide, moved) {
  await pyodide.loadPackage(["numpy", "matplotlib"], { messageCallback: moved });
  const missing = await pyodide.runPythonAsync(`
def _frame_missing_package():
    try:
        import numpy, matplotlib.path
    except ImportError as e:
        return e.name or str(e)
    return ""
_frame_missing_package()
`);
  if (missing) throw loadError(2, missing, `The calculation package ${missing} did not arrive`);
}

async function initializePythonHelpers(pyodide) {
  await checkEngineFiles(pyodide);          // FRAME ANDLOAD1 C: before the first engine import
  await pyodide.runPythonAsync(`
import json
from dataclasses import asdict, is_dataclass
# FRAME v97 BRIDGE 3: the app loads its roof-system packages ONCE, here, before any page's Python runs.
# Every page (1-4) boots through this helper.
# FRAME ARC-05a: through the application's ONE composition root. install_vocabulary() imports every installed
# package's CATEGORY module (which loads its content module) — exactly the two imports this helper made until
# ARC-05a, in the same order — and registers no roof system and loads no engine. The GEOMETRY modules are
# registered by the engine modules (module1_service, module2_assembly) through the same root. A package added
# later is its files in ENGINE_FILES + its entry in installed_packages.py; this helper does not change.
import installed_packages
installed_packages.install_vocabulary()
# FRAME v106.6g2 / B2: the shared appurtenance-review authority, imported once here so
# every page's Python can reach it, by the same rule as the package category modules.
import appurtenance_review


def _wb_to_plain(obj):
    if is_dataclass(obj):
        return _wb_to_plain(asdict(obj))
    if isinstance(obj, dict):
        return {str(k): _wb_to_plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_wb_to_plain(v) for v in obj]
    if hasattr(obj, "tolist"):
        return obj.tolist()
    return obj


def _wb_scope_summary(scope_result):
    # FRAME v98: the field covering comes from the ONE authority — module2_assembly.field_quantities, shaped by
    # field_summary. No loop over the scope lives here any more (v97.1's _wb_shake_ea read the first field line
    # and discarded its unit; page 2 printed a full replacement's 60.365 SQ as "60" under "Total shakes").
    from module2_assembly import field_summary, field_quantities_by_system, field_by_system_display
    plain = _wb_to_plain(scope_result)
    _by_sys = field_quantities_by_system(scope_result)
    if len(_by_sys) > 1:
        # FRAME ARC-06a r1: field covering from TWO OR MORE roof systems (e.g. a MODBIT replacement whose tie-in bills
        # wood-shake field on the shake side). field_summary RAISES here by design (v104d: one claim-level figure would
        # sum two coverings or pick one), which made page 2 unable to compute or Continue on such a claim. The page now
        # gets the PER-SYSTEM figures (the v104d authority, field_quantities_by_system) under each package's own field
        # label (module2_assembly.field_by_system_display), and the claim-level keys are None — nothing summed, nothing
        # picked. Single-system output: unchanged.
        plain["total_EA"] = None
        plain["field_qty"] = plain["field_unit"] = plain["field_qty_alt"] = plain["field_unit_alt"] = None
        plain["field_by_system"] = field_by_system_display(scope_result)
    else:
        fs = field_summary(scope_result)
        # total_EA: EXACT v97.1 value and semantics (C-5) — additive change only; the misleading name is a known-open.
        v = fs["legacy_total_EA"]
        try:
            v = float(v) if v is not None else 0.0
            plain["total_EA"] = int(v) if v.is_integer() else v
        except (TypeError, ValueError):
            plain["total_EA"] = 0
        # what page 2 renders: the figure IN ITS OWN UNIT, primary (SQ when present) + the alternate on a mixed claim
        plain["field_qty"], plain["field_unit"] = fs["field_qty"], fs["field_unit"]
        plain["field_qty_alt"], plain["field_unit_alt"] = fs["field_qty_alt"], fs["field_unit_alt"]
    plain["total_SF"] = plain.get("affected_SF_display_total")
    plain["valley_LF"] = plain.get("selected_valley_LF_total")
    # Each ridge's CONTACTED length — the run the repair actually touches. It bounds the vent (you
    # cannot replace more vent than the ridge you are working on), and a ridge with ZERO contact is
    # not in the repair at all and cannot be marked vented. It depends on the user's SELECTION, not
    # on the geometry, so it can only come from the compute.
    plain["ridge_contacts"] = {
        str(c.line_id): round(float(c.contact_LF), 2)
        for c in getattr(scope_result, "deduped_edges", ()) or ()
        if c.edge_type == "RIDGE"
    }
    return plain
`);
  checkRoofSystems(JSON.parse(await pyodide.runPythonAsync(INSTALLED_SYSTEMS_PYTHON)));      // FRAME ANDINT1 (N6): on every page, before the first call
}

async function boot(attempt) {
  const signal = attempt.signal;
  const startedAt = Date.now();
  let stepStarted = startedAt;
  let step = 0;
  const report = (change) => { if (!signal.aborted) tellProgress(change); };
  function enter(next) {
    if (signal.aborted) throw loadError(step || 1, "", "This load was replaced by a newer one");
    const now = Date.now();
    const stepMs = step ? Object.assign({}, loadProgress.stepMs, { [LOAD_STEPS[step - 1]]: now - stepStarted }) : {};
    step = next; stepStarted = now;
    report({ state: "loading", step, label: LOAD_STEPS[step - 1], done: 0, total: 0, startedAt, stepMs });
  }
  try {
    enter(1);
    await runRuntimeScript("pyodide.js", "loadPyodide", attempt);
    await runRuntimeScript("pyodide.asm.js", "_createPyodideModule", attempt);
    if (signal.aborted) throw loadError(1, "", "This load was replaced by a newer one");
    const pyodide = await globalThis.loadPyodide({ indexURL: atBase("pyodide/") });
    if (pyodide.version !== PYODIDE_VERSION) throw loadError(1, "pyodide", `The runtime is version ${pyodide.version}, and this app needs ${PYODIDE_VERSION}`);
    enter(2);
    await loadCalculationPackages(pyodide, () => report({}));
    enter(3);
    report({ total: ENGINE_FILES.length });
    await loadEngineFiles(pyodide, signal, (done) => report({ done }));
    enter(4);
    await initializePythonHelpers(pyodide);
    if (signal.aborted) throw loadError(4, "", "This load was replaced by a newer one");
    pyodideInstance = pyodide;
    report({ state: "ready", stepMs: Object.assign({}, loadProgress.stepMs, { [LOAD_STEPS[3]]: Date.now() - stepStarted }) });
    return pyodide;
  } catch (error) {
    report({ state: "failed" });
    throw error && error.engineLoad ? error : loadError(step, step === 1 ? "pyodide" : "", (error && error.message) || String(error));
  }
}

let loadsStarted = 0;
function startLoad() {
  if (loadAttempt) loadAttempt.stop();
  const control = new AbortController();
  const attempt = { signal: control.signal, fresh: loadsStarted > 0, fetch: plainFetch, fail: () => {}, stop: () => control.abort() };
  loadsStarted += 1;
  loadAttempt = attempt;
  // A request that never answers cannot hold the page: whoever waits on a replaced load is told so at once. Nor can a runtime that has gone quiet
  // because one of its files failed.
  const cut = new Promise((_resolve, reject) => {
    attempt.fail = (error) => { if (!control.signal.aborted) { if (loadAttempt === attempt && !pyodideInstance) tellProgress({ state: "failed" }); reject(error); control.abort(); } };
    control.signal.addEventListener("abort", () => {
      const error = loadError(1, "", "This load was replaced by a newer one");
      error.replaced = true;
      reject(error);
    });
  });
  const release = guardFetch(attempt);
  readyPromise = Promise.race([boot(attempt), cut]);
  readyPromise.then(release, release);
  return readyPromise;
}
const plainFetch = globalThis.fetch.bind(globalThis);

export function ready() {
  const gap = identityGap();                                                                // FRAME ANDINT1 (N1): never for an unnamed caller
  if (gap) return Promise.reject(gap);
  if (!readyPromise) startLoad();
  return readyPromise;
}

// Start over after a failed or stuck load. An engine that works is never replaced.
export function retryEngine() {
  return pyodideInstance || !openedBase ? ready() : startLoad();
}

// FRAME ARC-06a r1: a Python exception raised inside REAL Pyodide reaches JavaScript as a PythonError whose message is
// the WHOLE traceback (file paths, carets, frames). Pages show error.message verbatim, so the engine's NAMED stop (e.g.
// "…a SYSTEM BOUNDARY …") was buried under a traceback the user cannot act on — found by the real-Pyodide lane, not
// by the CPython stand-in, which already reports "PYTHON: <Type>: <message>". The page now gets exactly that shape in
// both runtimes; the full traceback stays on the error (.pythonTraceback) and in the console. Non-Python errors pass
// through untouched.
function pythonErrorForPage(err) {
  // (string operations only — no regex literals: bridge_selection_passthrough_regression's scanner refuses them)
  const text = err && typeof err.message === 'string' ? err.message : '';
  const type = err && typeof err.type === 'string' ? err.type : '';
  if (!type || text.indexOf('Traceback (most recent call last)') < 0) return err;
  const lines = text.trimEnd().split('\n');
  let i = -1;
  for (let k = lines.length - 1; k >= 0; k -= 1) {
    const ln = lines[k];
    if (ln.startsWith(' ')) continue;                       // frames, source and carets are indented
    const name = ln.split(':')[0];
    if (name === type || name.endsWith('.' + type)) { i = k; break; }
  }
  if (i < 0) return err;
  const first = lines[i];
  const dotted = first.split(':')[0];
  const msg = [type + first.slice(dotted.length)].concat(lines.slice(i + 1)).join('\n');
  const out = new Error('PYTHON: ' + msg);
  out.pythonTraceback = text;
  try { console.error(text); } catch (_e) {}
  return out;
}

// FRAME ANDLOAD1 B — ONE CALL AT A TIME. Inputs reach Python under shared names (xml_text, …) and the call itself starts a moment later, so two
// calls made together both read the LAST one's input: a roof could be answered with another roof's layout. Calls now wait their turn.
let callLine = Promise.resolve();
function runJson(pythonSource, globals = {}) {
  const answer = callLine.then(() => runJsonNow(pythonSource, globals));
  callLine = answer.catch(() => {});
  return answer;
}

async function runJsonNow(pythonSource, globals) {
  const pyodide = await ready();
  for (const [name, value] of Object.entries(globals)) pyodide.globals.set(name, value);
  try {
    const jsonText = await pyodide.runPythonAsync(pythonSource);
    return JSON.parse(jsonText);
  } catch (err) {
    throw pythonErrorForPage(err);
  } finally {
    for (const name of Object.keys(globals)) {
      try { pyodide.globals.delete(name); } catch (_e) {}
    }
  }
}

export async function roofLayout(xmlText) {
  return runJson(`
import json
from workbench_roof_layout import build_roof_layout
json.dumps(build_roof_layout(xml_text))
`, { xml_text: xmlText });
}

export async function scopeFromSelection(xmlText, uiSelection) {
  return runJson(`
import json
from workbench_seam import build_scope_from_ui_selection
ui_selection = json.loads(ui_selection_json)
result = build_scope_from_ui_selection(xml_text, ui_selection)
json.dumps(_wb_scope_summary(result))
`, { xml_text: xmlText, ui_selection_json: JSON.stringify(uiSelection || {}) });
}

export async function diagramData(xmlText, uiSelection) {
  return runJson(`
import json
from workbench_diagram_data import build_diagram_data
ui_selection = json.loads(ui_selection_json)
json.dumps(build_diagram_data(xml_text, ui_selection))
`, { xml_text: xmlText, ui_selection_json: JSON.stringify(uiSelection || {}) });
}

export async function workbenchUpdate(xmlText, uiSelection = {}) {
  return runJson(`
import json
from workbench_seam import build_scope_from_ui_selection
from workbench_diagram_data import build_diagram_data
from appurtenance_review import review_report
ui_selection = json.loads(ui_selection_json)
scope = build_scope_from_ui_selection(xml_text, ui_selection)
diagram = build_diagram_data(xml_text, ui_selection)
# FRAME v106.6g2 / B2 - the item-specific size/label review, from the ONE shared authority. It is
# RECOMPUTED here from the current xml and selection on every update, never read from a stored flag,
# so a page that has gone stale cannot report "nothing pending". The whole selection is handed over,
# bare, exactly as the two calls above receive it.
review = review_report(xml_text, ui_selection)
# ONE SERIALISER, USED EVERYWHERE. This function used to hand-build a SECOND, divergent scope dict
# with only three keys - so ridge_contacts (which _wb_scope_summary builds correctly) never reached
# the UI, every ridge read a contact of 0, and the "this ridge is not in the repair" guard fired on
# every ridge. THE DATA WAS ALWAYS THERE; the bridge simply never shipped it on the path page 2 uses.
#
# This is the THIRD time a duplicated serialisation path has silently dropped a field (v42: the
# diagram path dropped transition_repairs; the same build: total_SF came from a stale source). The
# duplicate is deleted rather than patched: workbenchUpdate now returns the canonical summary, so a
# field added to _wb_scope_summary is automatically available to every caller. A regression locks
# field parity so the two can never diverge again.
json.dumps({
    "scope": _wb_scope_summary(scope),
    "diagram": diagram,
    "reviews": review.as_dict(),
})
`, { xml_text: xmlText, ui_selection_json: JSON.stringify(uiSelection || {}) });
}

// --- Build A: carrier / comparison engine (page 3) -------------------------
// requiredScope: the confirmed-selection scope (same call page 2 uses), so page 3
// can display and verify the required numbers reproduce page 2's.
// transitionStates: which detected transitions are ACTIVE and by which path — PATH_A (auto,
// swept >=95%), PATH_B (user-asserted), or BOTH. The ENGINE decides; the UI only draws it.
export async function transitionStates(xmlText, uiSelection) {
  return runJson(`
import json
from workbench_seam import transition_states
json.dumps(_wb_to_plain(transition_states(xml_text, json.loads(ui_selection_json))))
`, { xml_text: xmlText, ui_selection_json: JSON.stringify(uiSelection || {}) });
}

export async function requiredScope(xmlText, uiSelection) {
  return scopeFromSelection(xmlText, uiSelection);
}

// buildCarrierSummary: carrier_scope_summary from confirmed manual-entry rows.
export async function buildCarrierSummary(rows) {
  return runJson(`
import json
from manual_carrier_entry import build_carrier_summary_from_manual_entry
rows = json.loads(rows_json)
summary = build_carrier_summary_from_manual_entry(rows)
json.dumps(_wb_to_plain(summary))
`, { rows_json: JSON.stringify(rows || []) });
}

// FRAME AP-04b r1b (C1) — page 3's carrier pipe-jack size question. pipeJackScope says whether it is relevant at all
// (the CONFIRMED page-2 selection holds a repaired 6 in or 8 in jack); pipeJackBinding returns the binding that ties
// one carrier row's size assertion to that row and those page-2 facts. ONE implementation, in Python — the engine
// recomputes the same binding from the selection it builds the report from, so a stale assertion counts for nothing.
export async function pipeJackScope(xmlText, uiSelection) {
  return runJson(`
import json
from pipe_jack_size_verification import scope_summary
json.dumps(scope_summary(xml_text, json.loads(ui_selection_json)))
`, { xml_text: xmlText || "", ui_selection_json: JSON.stringify(uiSelection || {}) });
}

export async function pipeJackBinding(xmlText, uiSelection, row) {
  return runJson(`
import json
from pipe_jack_size_verification import scope_facts, binding
json.dumps(binding(json.loads(row_json), scope_facts(xml_text, json.loads(ui_selection_json))))
`, { xml_text: xmlText || "", ui_selection_json: JSON.stringify(uiSelection || {}), row_json: JSON.stringify(row || {}) });
}

// buildScopeComparison: the real comparison. module2_result is a Python object that
// cannot cross the JS boundary, so assemble -> carrier-summary -> compare all run in
// one Python execution from (xmlText, uiSelection, carrierRows). Returns the status,
// required totals (for page-2 verification), and the scope_comparison lines page 3 renders.
export async function buildScopeComparison(xmlText, uiSelection, carrierRows) {
  return runJson(`
import json
from workbench_seam import build_scope_from_ui_selection
from manual_carrier_entry import build_carrier_summary_from_manual_entry
from comparison_caller import build_scope_comparison

from pipe_jack_size_verification import scope_facts as _pj_scope_facts
ui_selection = json.loads(ui_selection_json)
rows = json.loads(rows_json)
module2_result = build_scope_from_ui_selection(xml_text, ui_selection)
# FRAME AP-04b r1b: page-3 pipe-jack size assertions are checked against THIS confirmed selection and XML
carrier_summary = (build_carrier_summary_from_manual_entry(rows, pipe_jack_scope=_pj_scope_facts(xml_text, ui_selection))
                   if rows else None)
result = build_scope_comparison(module2_result, carrier_summary)

req = result.get("required") or {}
out = {
    "status": result["status"],
    "required_totals": _wb_to_plain(result.get("required_totals")),
    "required_shake": _wb_to_plain(req.get("SHAKE_FIELD_RR")),
    "carrier_parser_status": (carrier_summary or {}).get("parser_status"),
    "duplicate_comparison_categories": list((carrier_summary or {}).get("duplicate_comparison_categories", []) or []),
    "scope_comparison": _wb_to_plain(result.get("scope_comparison")),
}
# FRAME ARC-06a: the comparison is never a complete one while the scope holds refused / held work
from workbench_seam import scope_export_gate
_g = scope_export_gate(module2_result)
if _g.get("blocked"):
    out["scope_gate"] = _g
json.dumps(out)
`, { xml_text: xmlText, ui_selection_json: JSON.stringify(uiSelection || {}), rows_json: JSON.stringify(carrierRows || []) });
}

// buildModule3Report: the FULL Module 3 report pipeline in ONE Python execution.
// module2_result / carrier_summary are Python objects that cannot cross the JS boundary, so
// assemble -> carrier-summary -> comparison -> argument -> module3 inputs -> render -> to_html
// all run server-side here. Nothing is reimplemented in JS; page 4 only displays the HTML.
// carrierRows == null/[] -> REQUIRED_SCOPE_ONLY mode (no carrier estimate was provided).
export async function buildModule3Report(xmlText, uiSelection, carrierRows, vci, opts = {}) {
  // Report branding is PER-DEVICE, not per-claim: the logo + "Prepared by" text are stored in
  // localStorage on page 1 (deliberately separate from the sessionStorage claim state, so a claim
  // reset never wipes them). Read them here and carry them to the renderer as a base64 data URI +
  // free text. Absent -> the header degrades to the plain title + attribution line.
  let brandLogo = "", brandPreparedBy = "";
  try { brandLogo = localStorage.getItem("woodShakeBranding.logoDataUri") || ""; } catch (e) {}
  try { brandPreparedBy = localStorage.getItem("woodShakeBranding.preparedBy") || ""; } catch (e) {}
  return runJson(`
import json
from workbench_seam import build_scope_from_ui_selection, report_profile_for_selection
from manual_carrier_entry import build_carrier_summary_from_manual_entry
from comparison_caller import build_scope_comparison
from argument_caller import build_scope_argument
from module3_caller import build_module3_inputs, render_module3_report
from module3_language_guard import safe_export, user_item_labels
from workbench_roof_layout import build_roof_layout
from workbench_diagram_data import build_diagram_data
from report_diagram_svg import build_report_diagram_svg
from module3_report_renderer import to_html
from appurtenance_review import export_review_gate, clear_resolved_questions

ui_selection = json.loads(ui_selection_json)
rows = json.loads(rows_json)
vci = json.loads(vci_json)
opts = json.loads(opts_json)
photos = opts.get("photos") or []
attachments = opts.get("attachments") or []
reference_tags = opts.get("reference_tags") or ["CSSB", "IRC R905.8"]
claim_name = opts.get("claim_name") or "Wood Shake Repair"

# FRAME v106.6g2 / B2 - THE EXPORT BACKSTOP, FIRST, BEFORE ANYTHING IS BUILT. The reviews are
# RECOMPUTED from this xml and this selection: not read from a flag page 2 set, not inferred from
# whether a citation happens to contain a warning. So a claim reached straight from stored session
# data, a bypassed Continue handler, an old snapshot or a tampered confirmation all arrive here and
# are all refused the same way. Nothing is rendered on the blocked path - there is no projection, no
# html, and therefore nothing to print or download, never a partial report.
_review = export_review_gate(xml_text, ui_selection)
# FRAME ARC-06a - THE SECOND BACKSTOP: roof-system completeness. A scope holding ANY event the facet's own package
# refused, or any held mixed-roof operation, is not a complete required scope: nothing is rendered, exactly like the
# review block above. Computed from the engine's own result (workbench_seam.scope_export_gate), never a page flag.
from workbench_seam import scope_export_gate
_m2 = None
_scope_gate = {"blocked": False}
if not _review.get("blocked"):
    _m2 = build_scope_from_ui_selection(xml_text, ui_selection)
    _scope_gate = scope_export_gate(_m2)
if _review.get("blocked"):
    _result = {
        "mode": None, "status": None, "gated": True, "exported": False,
        "blocked": True, "blocked_reason": "APPURTENANCE_REVIEW_UNRESOLVED",
        "review": _review,
        "unresolved_ids": _review.get("unresolved_ids") or [],
        "unresolved_reasons": [i.get("reason_text") for i in (_review.get("unresolved") or [])],
        "html": "", "lines": [], "language_gate_hard": [],
        "sections": [], "carrier_parser_status": None,
        "duplicate_comparison_categories": [],
    }
elif _scope_gate.get("blocked"):
    _result = {
        "mode": None, "status": None, "gated": True, "exported": False,
        "blocked": True, "blocked_reason": _scope_gate["reason"],
        "blocked_message": _scope_gate["message"],
        "scope_gate": _scope_gate,
        "review": _review,
        "unresolved_ids": [], "unresolved_reasons": [],
        "html": "", "lines": [], "language_gate_hard": [],
        "sections": [], "carrier_parser_status": None,
        "duplicate_comparison_categories": [],
    }
else:
    # FRAME ARC-06a: the scope the gate just judged — built once (built here only if guard 1 above was bypassed,
    # so guard 2 below still receives a real scope to refuse)
    module2_result = _m2 if _m2 is not None else build_scope_from_ui_selection(xml_text, ui_selection)
    # Every relevant item is explicitly confirmed or corrected, so the internal question has been
    # ANSWERED and must not appear in a document a carrier reads. Presentation only: citations lose
    # that one clause; quantities, categories, units and the CONFIRM tier are untouched.
    _cleared = clear_resolved_questions(module2_result)
    module1_result = {"affected_SF": module2_result.affected_SF_raw_total}

    # v87: an estimate with carrier lines but ZERO in-scope ROOF lines is still a COMPARISON — every
    # required item reads as missing — not a degrade to REQUIRED_SCOPE_ONLY. page 4 passes
    # comparison_intended from page 3's mode (the single authority). With no in-scope rows,
    # build_carrier_summary_from_manual_entry([]) yields a present-but-empty summary, which
    # build_scope_comparison turns into the all-missing comparison. With no estimate at all (repair-scope),
    # comparison_intended is false -> carrier_summary stays None -> REQUIRED_SCOPE_ONLY, unchanged.
    # FRAME AP-04b r1b (C1): a page-3 pipe-jack size assertion counts only if it is bound to THIS confirmed
    # selection and XML — the engine recomputes the binding here; a stale or crafted one reads unverified.
    from pipe_jack_size_verification import scope_facts as _pj_scope_facts
    carrier_summary = (build_carrier_summary_from_manual_entry(rows, pipe_jack_scope=_pj_scope_facts(xml_text, ui_selection))
                       if (rows or opts.get("comparison_intended")) else None)

    comparison = build_scope_comparison(module2_result, carrier_summary)
    argument = build_scope_argument(module1_result, module2_result, comparison, carrier_summary, vci,
                                    photos=photos, attachments=attachments,
                                    reference_tags=reference_tags)["argument_pack"]
    # The report's picture AND its percentage come from the SAME layout + diagram data the page-2 totals
    # come from — never re-derived, never a placeholder. Failure to draw must not cost the report.
    _diagram = None
    _svg = ""
    try:
        _layout = build_roof_layout(xml_text)
        _diagram = build_diagram_data(xml_text, ui_selection)
        _svg = build_report_diagram_svg(_layout, _diagram)
    except Exception:
        _diagram = None
        _svg = ""
    _pct = ((_diagram or {}).get("summary") or {}).get("pct_of_roof")

    projection = build_module3_inputs(module1_result, module2_result, comparison, argument, vci,
                                      carrier_summary, photos=photos, attachments=attachments,
                                      reference_tags=reference_tags, diagram_pct=_pct)
    if _svg:
        projection["inputs"]["P3"]["diagram_svg"] = _svg

    rendered = render_module3_report(projection)
    mode = projection["sc"]["mode"]

    # The measured shake profile drives §3's shake-count derivation (per-shake coverage + shakes/SQ).
    # It rides along in the ui_selection the scope was built from — the SAME measurements Module 2 used —
    # so the derivation is never on the defaults. Presentation only; no computed value depends on it.
    # FRAME ARC-03a: a schema_version 1 selection carries NO legacy profile key (the seam above refused one), so its
    # profile comes from the ONE shared carry — the user's declared profile; a legacy selection reads exactly as before.
    shake_measurements = (ui_selection.get("shake_measurements") or ui_selection.get("shake_profile")
                          or report_profile_for_selection(xml_text, ui_selection))
    # Per-device branding (base64 logo + typed attribution), read from localStorage above. Presentation only.
    logo_data_uri = brand_logo or None
    prepared_by = brand_prepared_by or None

    # The §10.5 language guard governs export — we call it, never bypass or duplicate it.
    # FRAME AP-03 r1 (M3): the OTHER items' names this selection prints as item text are guarded with the captions.
    export = safe_export(dict(projection["inputs"]["P3"], user_item_labels=user_item_labels(ui_selection)),
                         review=_review,
                         render_fn=lambda: to_html(rendered, mode, claim_name,
                                                   {"kind": "PRODUCTION", "detail": "live claim"},
                                                   logo_data_uri=logo_data_uri,
                                                   prepared_by=prepared_by,
                                                   shake_measurements=shake_measurements))

    lines = ((comparison.get("scope_comparison") or {}).get("lines")) or []
    out = {
        "mode": mode,
        "status": comparison["status"],
        "carrier_parser_status": (carrier_summary or {}).get("parser_status"),
        "duplicate_comparison_categories": list((carrier_summary or {}).get("duplicate_comparison_categories", []) or []),
        "gated": bool(rendered.get("gated")),
        "sections": sorted(rendered.get("sections") or []),
        "exported": bool(export["exported"]),
        "language_gate_hard": list(export["gate"]["hard"]),
        "html": export["artifact"] if export["exported"] else "",
        "lines": _wb_to_plain(lines),
        "blocked": False,
        "review": _review,
        "review_questions_cleared": _cleared,
    }
    _result = out
# ONE trailing expression, in both paths: Pyodide's runPythonAsync returns the last expression's
# value and runJson JSON.parses it, so a module that ends on a statement returns None.
json.dumps(_result)
`, {
    xml_text: xmlText,
    ui_selection_json: JSON.stringify(uiSelection || {}),
    rows_json: JSON.stringify(carrierRows || []),
    vci_json: JSON.stringify(vci || {}),
    opts_json: JSON.stringify(opts || {}),
    brand_logo: brandLogo,
    brand_prepared_by: brandPreparedBy,
  });
}

// parseCarrierEstimate: LAYER A. Raw estimate text (from pdf.js on page 1) -> claim header +
// line items + proposed categories. Never fabricates: unfound header fields come back blank and
// an unmappable line comes back with category null + needs_mapping true. Empty/garbage text ->
// status TEXT_LAYER_ABSENT so page 3 can degrade to manual entry.
export async function parseCarrierEstimate(estimateText) {
  return runJson(`
import json
from carrier_layer_a import parse_carrier_estimate_text
json.dumps(_wb_to_plain(parse_carrier_estimate_text(estimate_text)))
`, { estimate_text: estimateText || "" });
}

// v73 DEFECT 1: the ONE operation authority, reachable from the manual entry paths. page 3 calls this
// on the description the user types (add AND edit) instead of hard-coding R&R — no second derivation.
export async function proposeOperation(description) {
  return runJson(`
import json
from carrier_layer_a import propose_operation
json.dumps(propose_operation(description))
`, { description: description || "" });
}

// FRAME OPFIX1: the same authority with its basis ({op, basis}), so page 3 can tell a stated activity from a bare material line.
export async function proposeActivity(description) {
  return runJson(`
import json
from carrier_layer_a import propose_activity
json.dumps(propose_activity(description))
`, { description: description || "" });
}

// v73 DEFECT 2: the hand-entry unit dropdown is DERIVED from the parser's own _UNITS list, so the
// dropdown and the parser cannot drift. Adding a unit to carrier_layer_a._UNITS makes it selectable.
export async function carrierUnitList() {
  return runJson(`
import json
from carrier_layer_a import UNIT_LIST
json.dumps(list(UNIT_LIST))
`, {});
}

// v75: which carrier categories resolve to MORE THAN ONE operation (Detach & Reset + new material),
// so page 3 can flag the ambiguity for review BEFORE the report is delivered. One authority: the same
// _partition_operations the approved side uses.
export async function mixedOperationCategories(rows) {
  return runJson(`
import json
from manual_carrier_entry import mixed_operation_categories
json.dumps(mixed_operation_categories(rows))
`, { rows: rows || [] });
}

// FRAME v105.5: which roof systems (coverings) are installed — the ONE place page 2 learns the list, so no
// JavaScript ever names a covering. Asks roof_systems.registered() after importing the engine path page 2
// computes through (workbench_seam), so exactly the packages that path registers are listed. Each row takes
// its package's own display label for its field covering where it declares one, else the bare id.
// -> [{system_id, label, operations}], sorted by system_id. With one package installed: exactly one row.
// FRAME ANDINT1 (N8 / REQ1): operations = the registry's own answer for each kind of work, {name: 'IMPLEMENTED' | 'NOT_DECLARED'}. A field repair
// (field_repair_layers) and a repair across a pitch break (localized_transition_repair_scope) are separate rows of it.
export async function registeredRoofSystems() {
  return runJson(`
import json
import workbench_seam  # noqa: F401 — page 2's engine path; importing it registers the installed roof systems
import roof_systems as _RS
import shared_category_registry as _R
import package_content as _PC
_labels = _PC.display_labels()
_rows = []
for _sid in sorted(_RS.registered()):
    try:
        _label = _labels.get(_R.field_category_id(_sid)) or _sid
    except Exception:
        _label = _sid
    _rows.append({"system_id": _sid, "label": str(_label), "operations": _RS.capabilities(_sid)["operations"]})
json.dumps(_rows)
`, {});
}

// FRAME ANDINT1 (N8): may a localized repair START across this pitch break? The engine's own rule (transition_events.localized_transition_geometry, the
// one that later holds or bills it) is asked before any form opens, and each side says separately whether its covering declares that work.
// -> {ok, code, reason, surfaces: [{face_id, system_id, declared}]}
export async function localizedRepairStart(xmlText, uiSelection, edgeId) {
  return runJson(`
import json
from eagleview_geometry_parser import parse_eagleview_geometry as _parse
from workbench_diagram_data import _confirmed_selection_from_ui as _confirmed
from transition_events import (localized_transition_geometry as _start, confirmed_transitions as _breaks, LOCAL_TRANSITION_OPERATION as _OP,
                               _facet_system)
from module2_assembly import _high_slope_faces, LOCAL_TRANSITION_HIGH as _HIGH
import roof_systems as _RS
_sel = json.loads(ui_selection_json)
_geom = _parse(xml_text)
_cs = _confirmed(_geom, _sel)
for _k in ("excluded_facets", "high_slope_facets"):
    if _sel.get(_k):
        _cs = {**dict(_cs), _k: list(_sel[_k])}
_t = next((c for c in _breaks(_geom) if str(c.edge_id) == edge_id), None)
_sides = []
for _f in ((str(_t.face_a_id), str(_t.face_b_id)) if _t is not None else ()):
    _s = _facet_system(_f, _cs)
    _sides.append({"face_id": _f, "system_id": _s, "declared": bool(_s) and _RS.declares_operation(_s, _OP)})
_g = _start(_geom, _cs, edge_id)
_code, _why = _g["hold"], _g["problem"]
if _code is None:
    _high = sorted({str(f) for f in _high_slope_faces(_cs)} & {_g["lower_face_id"], _g["upper_face_id"]})
    if _high:
        _code, _why = _HIGH, f"{', '.join(_high)} is marked 2-story, and the settled rule does not cover that"
json.dumps({"ok": _code is None, "code": _code, "reason": _why, "surfaces": _sides})
`, { xml_text: xmlText, ui_selection_json: JSON.stringify(uiSelection || {}), edge_id: String(edgeId) });
}

// FRAME ARC-03a: what page 1 may ask about each INSTALLED roof system — the same registry rows page 2 lists, plus
// each package's own profile declaration (the settings a declared profile must carry and any visibly labelled
// presets). No JavaScript catalog: a package added later appears here by registering.
// -> [{system_id, label, profile: {settings: {name: {nullable, choices}}, presets: {id: {label, settings}}} | null}]
export async function materialProfileCatalog() {
  return runJson(INSTALLED_SYSTEMS_PYTHON, {}).then(checkRoofSystems);
}
const INSTALLED_SYSTEMS_PYTHON = `
import json
import workbench_seam  # noqa: F401 — page 2's engine path
import module1_service  # noqa: F401 — registers every installed roof-system package (its registration site)
import roof_systems as _RS
import shared_category_registry as _R
import package_content as _PC
_labels = _PC.display_labels()
_rows = []
for _sid in sorted(_RS.registered()):
    try:
        _label = _labels.get(_R.field_category_id(_sid)) or _sid
    except Exception:
        _label = _sid
    _rows.append({"system_id": _sid, "label": str(_label), "profile": _RS.profile_declaration(_sid)})
json.dumps(_rows)
`;

// FRAME ANDLOAD1 C: the registry's own answer must be the one this version was built with.
function checkRoofSystems(rows) {
  if (JSON.stringify(rows) !== JSON.stringify(ENGINE_IDENTITY.roof_systems)) throw identityError("", "The installed roof systems do not match this version of the app.");
  return rows;
}

// FRAME ARC-06a (B3): the ids and labels page 2 / page 3 show, from THE category authority (shared_category_registry +
// package content, through category_surfaces.py). The pages hold no category list of their own; they fill empty
// containers from this on load. A package registered later appears here by registering.
export async function categorySurfaces() {
  return runJson(`
import json
import category_surfaces as _CS
json.dumps(_CS.category_surfaces())
`, {});
}

// FRAME AP-03 r1 (M3): page 2's Continue asks THE §10.5 guard (module3_language_guard — the one copy of the term lists)
// about the OTHER items' names the selection would carry, so a hard term is refused on page 2, naming the item and the
// term, before anything is carried forward. The same guard refuses the export (buildModule3Report) whatever the route.
// -> {hard: [{label, term}], soft: [{label, term}]}
export async function scanUserItemLabels(uiSelection) {
  return runJson(`
import json
from module3_language_guard import scan_text, user_item_labels
_hard, _soft = [], []
for _label in user_item_labels(json.loads(ui_selection_json)):
    _r = scan_text(_label)
    _hard += [{"label": _label, "term": _t} for _t in _r["hard"]]
    _soft += [{"label": _label, "term": _t} for _t in _r["soft"]]
json.dumps({"hard": _hard, "soft": _soft})
`, { ui_selection_json: JSON.stringify(uiSelection || {}) });
}

// FRAME ARC-03a: THE Python validator (core/contracts/project_config.py), asked from the browser so no page holds a
// second copy of the rules. With no selection: the project header against this XML (page 1 Continue). With a
// selection (saved-claim load, ARC-03a r1): workbench_seam.validate_saved_claim — the project as the seam carries
// it AND the confirmed selection computed by the engine. ANY engine refusal is a refusal (fail closed).
// -> {ok: true, project_config} | {ok: false, error, missing_declaration}
export async function validateProjectConfig(xmlText, projectConfig, selection = null) {
  return runJson(`
import json
import workbench_seam  # noqa: F401
import module1_service  # noqa: F401 — registers every installed roof-system package
import project_config as _PCFG
_cfg = json.loads(cfg_json)
_sel = json.loads(sel_json)
try:
    if _sel is None:
        _hdr = _PCFG.validate_project_config(_cfg, xml_text=xml_text, selection={})
    else:
        _hdr = workbench_seam.validate_saved_claim(xml_text, _sel, _cfg)
    _out = {"ok": True, "project_config": _hdr}
except Exception as _e:   # fail closed: whatever the engine refuses, the claim is refused (never half-loaded)
    _out = {"ok": False, "error": str(_e) or type(_e).__name__,
            "missing_declaration": isinstance(_e, _PCFG.MaterialDeclarationMissing)}
json.dumps(_out)
`, { xml_text: String(xmlText || ""), cfg_json: JSON.stringify(projectConfig ?? null),
     sel_json: JSON.stringify(selection ?? null) });
}

globalThis.WoodShakePyodideBridge = {
  ready, roofLayout, scopeFromSelection, diagramData,
  workbenchUpdate,
  requiredScope, buildCarrierSummary, buildScopeComparison, buildModule3Report, transitionStates,
  parseCarrierEstimate, registeredRoofSystems, materialProfileCatalog, validateProjectConfig,
  categorySurfaces,
};
