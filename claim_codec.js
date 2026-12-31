// claim_codec.js — THE saved-claim codec (FRAME ARC-03a, r2). ONE format/version authority, imported by page 4 (Save)
// and page 1 (Load), so the two can never drift (they each held a copy of 'woodshake-claim' / 'v81' before).
//
// File format: { "format": "frame-claim", "schema_version": 1, "savedAt": ISO-8601, "state": {...} }
//   state.projectConfig   the canonical ProjectConfig (core/contracts/project_config.py) INCLUDING `selection`, the
//                         confirmed page-2 selection — the ONLY copy of the selection in the file
//   state.claimState      the confirmed claim minus its uiSelection (rebuilt on load from projectConfig)
//   state.page2Payload, state.page2Restore, state.carrierConfirmation, state.reportEvidence — as the pages keep them
// Photos are saved BY REFERENCE (name + caption, never bytes). Per-device branding is never read or written here.
//
// LOAD = VALIDATE EVERYTHING, THEN ONE COMMIT (ARC-03a r1 + r2; schema doc §4–§6):
//   1. decodeClaimText(): the envelope AND every browser-state invariant — the confirmed selection's page-2 shape,
//      the by-reference evidence shape, every cross-reference between the copies the pages read (one roof, one
//      project, one soffit, no second material authority) and (r2) page 2's workbench snapshot: readable by page 2,
//      and holding exactly the confirmed choices. Content the engine owns (profiles, systems, ids, geometry, the
//      selection's computability) is checked by THE Python validator, which the caller runs next (the bridge's
//      validateProjectConfig).
//   1b. verifyClaimLayout(obj, layout) (r2): with the layout THE bridge builds from the file's own XML, the file's
//      saved layout (if any) must be exactly it, and the snapshot must name only this roof's ids and rebuild exactly
//      the confirmed selection on it. The roof layout is DERIVED: a file's copy is never written; the verified layout
//      is the only one a load writes. Nothing is written until all of 1, the validator and 1b have passed.
//   2. applyClaimToSession(): a TRANSACTION over the claim keys —
//        stage   every new value under woodShakeWorkbench.claimLoadTxn.<key>   (no claim key touched)
//        commit  ONE setItem of the marker woodShakeWorkbench.claimLoadTxn       (the commit point)
//        settle  copy the staged values over the claim keys, then remove the staging and the marker
//      A failure while staging or at the commit (transient OR persistent — e.g. every setItem refused) removes the
//      staging and leaves every pre-existing key byte-identical: the load did not happen. After the commit the new
//      claim IS the active claim (it is durable in the staging keys); if settling cannot finish, the marker stays and
//      EVERY page finishes it before reading anything (settleOrStop) — or stops, showing why — so no page ever reads
//      a half-written claim.
// An old 'woodshake-claim' (v81) file is REFUSED with a clear message (owner waiver D9): no migration, no partial write,
// the file itself untouched.

export const CLAIM_FORMAT = 'frame-claim';
export const CLAIM_SCHEMA_VERSION = 1;
export const LEGACY_CLAIM_FORMATS = ['woodshake-claim'];
export const CLAIM_PREFIX = 'woodShakeWorkbench.';
export const PROJECT_CONFIG_SESSION_KEY = 'projectConfig';
export const PROJECT_CONFIG_SELECTION_KEY = 'project_config';   // where the header rides on a ui selection
// FRAME IMPFIX3: which intake the session holds. A new random value is written by every Continue on page 1, every claim load and
// every Start New Claim. Every page compares it, so a page the browser kept can tell that its claim was replaced even when the
// roof, the ids and the project are the same. It describes this browser tab only: a claim file never carries it.
export const SESSION_STAMP_KEY = 'sessionStamp';

const HEADER_KEYS = ['schema_version', 'project_id', 'job_objective', 'materials', 'source'];
const FILE_STATE_KEYS = ['projectConfig', 'claimState', 'page2Payload', 'page2Restore', 'carrierConfirmation',
                         'reportEvidence'];
// Every session key a load replaces (page2Selection is rebuilt from projectConfig.selection, as page 2 writes it).
export const CLAIM_SESSION_KEYS = ['projectConfig', 'claimState', 'page2Payload', 'page2Selection', 'page2Restore',
                                   'carrierConfirmation', 'reportEvidence'];

export class ClaimCodecError extends Error {}

function fail(message) { throw new ClaimCodecError(message + ' Your current claim is unchanged.'); }

function isObj(v) { return v !== null && typeof v === 'object' && !Array.isArray(v); }

export function canonical(v) {
  if (Array.isArray(v)) return '[' + v.map(canonical).join(',') + ']';
  if (isObj(v)) return '{' + Object.keys(v).sort().map((k) => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}';
  return JSON.stringify(v);
}

function readJson(storage, key) {
  const raw = storage.getItem(CLAIM_PREFIX + key);
  if (raw == null) return null;
  try { return JSON.parse(raw); } catch (_e) { return undefined; }   // undefined = present but unreadable
}

export function headerOf(projectConfig) {
  const out = {};
  for (const k of Object.keys(projectConfig || {})) if (k !== 'selection') out[k] = projectConfig[k];
  return out;
}

// FRAME IMPFIX1: which measurement is this text? The ONE implementation: page 3 writes it on the carrier confirmation, page 4
// and the checks below compare it. It tells roofs apart within one browser session or claim file; it is not a security check.
export function roofKeyOf(xmlText) {
  const s = String(xmlText || '');
  let a = 5381, b = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    a = ((a << 5) + a + c) | 0;
    b = Math.imul(b ^ c, 0x01000193);
  }
  const hex = (n) => (n >>> 0).toString(16).padStart(8, '0');
  return 'roof1:' + hex(a) + hex(b) + ':' + s.length;
}

// FRAME IMPFIX3: were these carrier lines last confirmed for another measurement, or put back for review by a roof replacement?
function carrierLinesAwaitReview(cc, xmlText) {
  return isObj(cc) && (cc.roofReview === true || (typeof cc.roofKey === 'string' && cc.roofKey !== roofKeyOf(xmlText)));
}

// ---------------------------------------------------------------------------------------------------- SAVE
// -> the claim object to write. Throws ClaimCodecError (nothing is written) when the session cannot be saved in the
// current format: no confirmed claim, no project configuration (a pre-ARC-03a session), or a declaration that
// changed after the scope was confirmed (stale work is never exported).
export function encodeClaim(storage, now = new Date()) {
  const claim = readJson(storage, 'claimState');
  if (!isObj(claim) || !isObj(claim.uiSelection)) {
    throw new ClaimCodecError('There is no confirmed claim in this session to save. Build the scope first.');
  }
  const header = readJson(storage, PROJECT_CONFIG_SESSION_KEY);
  if (!isObj(header)) {
    throw new ClaimCodecError('This claim has no project configuration (it was started before this version), so it '
      + 'cannot be saved in the current claim format. Start it from page 1 and declare the roof system.');
  }
  const carried = claim.uiSelection[PROJECT_CONFIG_SELECTION_KEY];
  if (!isObj(carried) || canonical(carried) !== canonical(header)) {
    throw new ClaimCodecError('The project’s roof-system declaration changed after the scope was confirmed. '
      + 'Return to page 2 and press Continue again so the scope is recomputed, then save.');
  }
  if (carrierLinesAwaitReview(readJson(storage, 'carrierConfirmation'), claim.xmlText)) {      // FRAME IMPFIX3: page 3 is the fix
    throw new ClaimCodecError('The roof measurement was replaced after the carrier lines were confirmed. Open page 3, review the '
      + 'building of every carrier line and press Continue there, then save.');
  }
  const selection = Object.assign({}, claim.uiSelection);
  delete selection[PROJECT_CONFIG_SELECTION_KEY];
  const claimRest = Object.assign({}, claim);
  delete claimRest.uiSelection;
  const state = { projectConfig: Object.assign({}, header, { selection }), claimState: claimRest };
  for (const k of ['page2Payload', 'page2Restore', 'carrierConfirmation', 'reportEvidence']) {
    let val = readJson(storage, k);
    if (val == null || val === undefined) continue;
    if (k === 'reportEvidence' && isObj(val) && Array.isArray(val.photos)) {
      val = Object.assign({}, val, {
        photos: val.photos.map((p) => ({ name: String((p && p.name) || ''), caption: String((p && p.caption) || '') }))
      });
    }
    if (k === 'page2Payload' && isObj(val) && 'roofData' in val) {   // r2: derived from the XML; rebuilt on load
      val = Object.assign({}, val);
      delete val.roofData;
    }
    state[k] = val;
  }
  const obj = { format: CLAIM_FORMAT, schema_version: CLAIM_SCHEMA_VERSION, savedAt: now.toISOString(), state };
  try { decodeClaimObject(obj); }   // the saver never writes a file the loader would refuse
  catch (e) {
    throw new ClaimCodecError('This session cannot be saved as a claim file: '
      + String(e && e.message ? e.message : e).replace(' Your current claim is unchanged.', '')
      + ' Return to page 2 and press Continue so the claim is confirmed again, then save.');
  }
  return obj;
}

// ---------------------------------------------------------------------------------------------------- LOAD
export function decodeClaimText(text) {
  let obj;
  try { obj = JSON.parse(text); }
  catch (_e) { fail('This file could not be read as a claim (it is not valid JSON).'); }
  return decodeClaimObject(obj);
}

// ------------------------------------------------------------------------------------------- import invariants
// The CONFIRMED selection page 2 emits for a declared project (page2.html buildUiSelection): these keys, always.
const SELECTION_ARRAYS = ['valley_intersections', 'appurtenances', 'notches', 'user_appurtenance_repairs',
                          'transition_repairs', 'high_slope_facets', 'ridge_vents', 'replaced_facets'];
const SELECTION_REQUIRED = SELECTION_ARRAYS.concat(['eave_iws', 'soffit_depth_in', 'xml_text']);
// Optional: appurtenance_reviews (absent = no confirmations, as page 2 reads a pre-B2 snapshot) and excluded_facets
// (absent = none). FRAME AP-04b r2: appurtenance_components — the vent-pipe rain cap / cap + collar rows, present ONLY when
// a cap is chosen (absent = none; a claim without one is the r1d selection). Anything else — above all a second material
// authority — is refused, which is also how an r1d reader refuses a file that carries rain caps (never misread).
const SELECTION_OPTIONAL = ['appurtenance_reviews', 'excluded_facets', 'appurtenance_components',
                            'chimney_top_components',       // FRAME AP-04c r1: present ONLY when a chimney-top part is chosen
                            'repair_patch_clusters',        // FRAME MB-01b R4a r1: present ONLY when a combined patch is confirmed
                            'field_repairs', 'field_repair_groups',    // FRAME MB-01b R4b r1: present ONLY with a field repair / decision
                            'wall_runs',                               // FRAME MB-01b R5a r1: present ONLY with a wall-run answer
                            'application_methods', 'edge_assemblies', 'valley_assemblies',   // FRAME MB-01b Q4-EDGE r1 / Q2-VALLEY r1: present ONLY with an answer
                            'layer_stacks',                 // FRAME MB-01b Q5-LAYERS r1: present ONLY with a confirmed layer-stack answer
                            'localized_transition_repairs',   // FRAME MB-01b OS-LOCAL r1: present ONLY with a localized pitch-break repair
                            'low_slope_components', 'low_slope_marker_inventory'];   // FRAME MB-01c / Q8-A r1: present together ONLY with a shared low-slope object
const COMPONENT_ROW_KEYS = ['marker_id', 'source', 'host_face_id', 'jack_type', 'rain_cap', 'collar'];
// FRAME MB-01b R4a r1: the combined-repair-patch row (module2_assembly validates it against the roof and the confirmed items)
const REPAIR_PATCH_ROW_KEYS = ['cluster_id', 'host_face_id', 'members', 'x', 'y', 'width', 'height'];
const REPAIR_PATCH_MEMBER_KEYS = ['source', 'marker_id'];
const PATCH_CLUSTER_SNAPSHOT_KEYS = ['hostFacetId', 'members', 'x', 'y', 'width', 'height', 'confirmed', 'memberSigs'];
// FRAME MB-01b R4b r1: the field-repair rows (module2_assembly validates them against the roof) and page 2's snapshot records
const FIELD_REPAIR_ROW_KEYS = ['repair_id', 'host_face_id', 'repair_type', 'x', 'y', 'width', 'height', 'suitability_confirmed'];
const FIELD_REPAIR_GROUP_ROW_KEYS = ['group_id', 'host_face_id', 'members', 'decision', 'x', 'y', 'width', 'height'];
const FIELD_REPAIR_DECISIONS = ['CONTINUOUS', 'COMBINE_CAP', 'KEEP_SEPARATE'];
const FIELD_REPAIR_SNAPSHOT_KEYS = ['hostFacetId', 'repairType', 'x', 'y', 'width', 'height', 'suitability', 'sharedPoint', 'confirmed'];
const FIELD_REPAIR_GROUP_SNAPSHOT_KEYS = ['hostFacetId', 'members', 'decision', 'x', 'y', 'width', 'height', 'confirmed', 'memberSigs'];
// FRAME MB-01b R5a r1: one wall-run answer row (module2_assembly validates it against the engine's own wall-run inventory)
const WALL_RUN_ROW_KEYS = ['line_id', 'host_face_id', 'designation', 'termination', 'cant', 'cant_existing', 'cant_confirmed'];
const WALL_RUN_SNAPSHOT_KEYS = ['hostFacetId', 'designation', 'termination', 'cantExisting', 'cant', 'cantConfirmed'];
// FRAME MB-01b Q4-EDGE r1: one confirmed application-method row per facet and one confirmed edge-assembly row per eave / rake run
// (module2_assembly validates both against the engine's own edge-run inventory and the covering's declared methods)
const APPLICATION_METHOD_ROW_KEYS = ['face_id', 'existing', 'proposed', 'confirmed'];
// FRAME MB-01b Q2-VALLEY r1: the valley-assembly row (module2_assembly validates it against the roof's valley runs)
const VALLEY_ASSEMBLY_ROW_KEYS = ['run_id', 'line_ids', 'host_face_ids', 'structure_id', 'run_LF', 'proposed_method', 'assembly',
                                  'cap_width_in', 'lap_in', 'suitability', 'confirmed'];
// FRAME MB-01b Q5-LAYERS r1: one confirmed layer-stack assignment row (module2_assembly validates it against the roof and the covering)
const LAYER_STACK_ROW_KEYS = ['assignment_id', 'kind', 'facets', 'stack_status', 'layers', 'board_status', 'deck',
                              'substrate_suitable', 'confirmed'];
const LAYER_STACK_ROW_FACET_KEYS = ['face_id', 'structure_id', 'area_SF', 'existing_method', 'proposed_method'];   // + the binding (DIR-Q5-B-03)
const LAYER_STACK_ROW_LAYER_KEYS = ['layer_id', 'kind', 'board_type', 'material', 'thickness_in', 'operation', 'suitable', 'like_kind'];
const EDGE_ASSEMBLY_ROW_KEYS = ['line_id', 'host_face_id', 'structure_id', 'edge_type', 'run_LF', 'proposed_method', 'method',
                                'metal', 'metal_operation', 'strip_width_in', 'confirmed'];
const sameKeys = (o, keys) => isObj(o) && canonical(Object.keys(o).sort()) === canonical(keys.slice().sort());
const isFieldRepairRow = (r) => sameKeys(r, FIELD_REPAIR_ROW_KEYS) && isStr(r.repair_id) && r.repair_id.length > 0
  && isStr(r.host_face_id) && r.host_face_id.length > 0 && FIELD_REPAIR_TYPES.includes(r.repair_type)
  && isFiniteNum(r.x) && isFiniteNum(r.y) && isFiniteNum(r.width) && isFiniteNum(r.height) && r.width > 0 && r.height > 0
  && (r.repair_type === 'FULL_DEPTH' ? r.suitability_confirmed === null
    : (r.suitability_confirmed === true || r.suitability_confirmed === false || r.suitability_confirmed === null));
const isFieldRepairGroupRow = (g) => sameKeys(g, FIELD_REPAIR_GROUP_ROW_KEYS) && isStr(g.group_id) && g.group_id.length > 0
  && isStr(g.host_face_id) && g.host_face_id.length > 0 && FIELD_REPAIR_DECISIONS.includes(g.decision)
  && Array.isArray(g.members) && g.members.length >= 2 && g.members.every((m) => isStr(m) && m.length > 0)
  && new Set(g.members).size === g.members.length
  && (g.decision === 'KEEP_SEPARATE' ? [g.x, g.y, g.width, g.height].every((v) => v === null)
    : (isFiniteNum(g.x) && isFiniteNum(g.y) && isFiniteNum(g.width) && isFiniteNum(g.height) && g.width > 0 && g.height > 0));
// FRAME MB-01b R5b r1: a PARAPET row may also carry `parapet` (K2) — read strictly, never repaired; any other extra key refuses
const hasParapet = (r) => isObj(r) && Object.prototype.hasOwnProperty.call(r, 'parapet');
const isWallRunRow = (r) => (sameKeys(r, WALL_RUN_ROW_KEYS) || (hasParapet(r) && sameKeys(r, WALL_RUN_ROW_KEYS.concat(['parapet']))))
  && isStr(r.line_id) && r.line_id.length > 0   // FRAME MB-01b R5a r1
  && isStr(r.host_face_id) && r.host_face_id.length > 0 && WALL_DESIGNATIONS.includes(r.designation)
  && (() => { const e = readWallRunEntry(Object.assign({ hostFacetId: r.host_face_id, designation: r.designation,
    termination: r.termination, cantExisting: r.cant_existing, cant: r.cant, cantConfirmed: r.cant_confirmed },
    hasParapet(r) ? { parapet: r.parapet } : {}));
    return Boolean(e) && e.termination === r.termination && e.cant === r.cant && e.cantExisting === r.cant_existing
      && e.cantConfirmed === r.cant_confirmed && (hasParapet(r) ? canonical(e.parapet) === canonical(r.parapet) : !e.parapet); })();
const isApplicationMethodRow = (r) => sameKeys(r, APPLICATION_METHOD_ROW_KEYS) && r.confirmed === true   // FRAME MB-01b Q4-EDGE r1
  && isStr(r.face_id) && r.face_id.length > 0 && !r.face_id.includes('+')
  && readApplicationMethodEntry({ existing: r.existing, proposed: r.proposed }) !== null;
const isEdgeAssemblyRow = (r) => sameKeys(r, EDGE_ASSEMBLY_ROW_KEYS) && r.confirmed === true                // FRAME MB-01b Q4-EDGE r1
  && isStr(r.line_id) && r.line_id.length > 0
  && readEdgeAssemblyEntry({ hostFacetId: r.host_face_id, structureId: r.structure_id, edgeType: r.edge_type, runLF: r.run_LF,
    proposedMethod: r.proposed_method, method: r.method, metal: r.metal, metalOperation: r.metal_operation,
    stripWidthIn: r.strip_width_in }) !== null;
const isValleyAssemblyRow = (r) => sameKeys(r, VALLEY_ASSEMBLY_ROW_KEYS) && r.confirmed === true            // FRAME MB-01b Q2-VALLEY r1
  && isStr(r.run_id) && r.run_id.length > 0
  && readValleyAssemblyEntry({ lineIds: r.line_ids, hostFacetIds: r.host_face_ids, structureId: r.structure_id, runLF: r.run_LF,
    proposedMethod: r.proposed_method, assembly: r.assembly, capWidthIn: r.cap_width_in, lapIn: r.lap_in,
    suitability: r.suitability }) !== null;
// FRAME IMPLAYER1: the row's one optional key, surface_work (absent in every file saved before it), read by the same reader page 2 uses
const isSurfaceWorkRow = (w) => sameKeys(w, ['choice', 'areas']) && Array.isArray(w.areas) && w.areas.every((a) => sameKeys(a, ['face_id', 'area_SF']));
const isLayerStackRow = (r) => isObj(r) && sameKeys(r, LAYER_STACK_ROW_KEYS.concat('surface_work' in r ? ['surface_work'] : []))
  && (!('surface_work' in r) || isSurfaceWorkRow(r.surface_work)) && r.confirmed === true                 // FRAME MB-01b Q5-LAYERS r1
  && isStr(r.assignment_id) && r.assignment_id.length > 0 && r.assignment_id === r.assignment_id.trim() && r.assignment_id.length <= 64
  && Array.isArray(r.facets) && r.facets.every((f) => sameKeys(f, LAYER_STACK_ROW_FACET_KEYS))
  && Array.isArray(r.layers) && r.layers.every((l) => sameKeys(l, LAYER_STACK_ROW_LAYER_KEYS))
  && readLayerStackEntry({ kind: r.kind,
    facets: r.facets.map((f) => ({ faceId: f.face_id, structureId: f.structure_id, areaSF: f.area_SF,
      existingMethod: f.existing_method, proposedMethod: f.proposed_method })),
    stackStatus: r.stack_status,
    layers: r.layers.map((l) => ({ layerId: l.layer_id, kind: l.kind, boardType: l.board_type, material: l.material,
      thicknessIn: l.thickness_in, operation: l.operation, suitable: l.suitable, likeKind: l.like_kind })),
    boardStatus: r.board_status, deck: r.deck, substrateSuitable: r.substrate_suitable,
    ...('surface_work' in r ? { surfaceWork: { choice: r.surface_work.choice,
      areas: r.surface_work.areas.map((a) => ({ faceId: a.face_id, areaSF: a.area_SF })) } } : {}) }) !== null;
const isPatchMember = (m) => isObj(m) && canonical(Object.keys(m).sort()) === canonical(REPAIR_PATCH_MEMBER_KEYS.slice().sort())
  && (m.source === 'XML' || m.source === 'USER') && typeof m.marker_id === 'string' && m.marker_id.length > 0;
const isFiniteNum = (v) => typeof v === 'number' && Number.isFinite(v);
// FRAME MB-01b OS-LOCAL r1: one localized pitch-break repair row (module2_assembly._lt_validate_rows validates it against the roof)
const LOCAL_TRANSITION_ROW_KEYS = ['repair_id', 'edge_id', 's0', 's1', 'd0', 'd1',
                                   'base_cut_s0', 'base_cut_s1', 'base_cut_d0', 'base_cut_d1', 'cap_cut_s0', 'cap_cut_s1',
                                   'cap_cut_d0', 'cap_cut_d1', 'strip_cut_s0', 'strip_cut_s1', 'strip_cut_d0', 'strip_cut_d1',
                                   'strip_s0', 'strip_s1', 'strip_width_in', 'existing_strip_width_in', 'confirmation'];
const LOCAL_TRANSITION_CONFIRMATION_ROW_KEYS = ['binding', 'assembly_known', 'strip_disturbed', 'retained_suitable',
                                                'interfaces_sufficient'];
const isLocalTransitionRow = (r) => sameKeys(r, LOCAL_TRANSITION_ROW_KEYS) && isStr(r.repair_id) && r.repair_id.length > 0
  && (r.confirmation === null || sameKeys(r.confirmation, LOCAL_TRANSITION_CONFIRMATION_ROW_KEYS))
  && readLocalTransitionEntry({ edgeId: r.edge_id, s0: r.s0, s1: r.s1, d0: r.d0, d1: r.d1,
    baseCutS0: r.base_cut_s0, baseCutS1: r.base_cut_s1, baseCutD0: r.base_cut_d0, baseCutD1: r.base_cut_d1,
    capCutS0: r.cap_cut_s0, capCutS1: r.cap_cut_s1, capCutD0: r.cap_cut_d0, capCutD1: r.cap_cut_d1,
    stripCutS0: r.strip_cut_s0, stripCutS1: r.strip_cut_s1, stripCutD0: r.strip_cut_d0, stripCutD1: r.strip_cut_d1,
    stripS0: r.strip_s0, stripS1: r.strip_s1, stripWidthIn: r.strip_width_in,
    existingStripWidthIn: r.existing_strip_width_in,
    confirmation: r.confirmation === null ? null : { binding: r.confirmation.binding,
      assemblyKnown: r.confirmation.assembly_known, stripDisturbed: r.confirmation.strip_disturbed,
      retainedSuitable: r.confirmation.retained_suitable, interfacesSufficient: r.confirmation.interfaces_sufficient } }) !== null;
// FRAME AP-04c r1: the chimney-top row (module2_assembly validates its values against the roof and the linked chimney)
const CHIMNEY_TOP_ROW_KEYS = ['marker_id', 'source', 'host_face_id', 'group', 'flue_caps', 'chase_cover', 'shroud',
                              'vent_caps', 'operation'];
// FRAME AP-04c r1: an OTHER item may never carry a chimney-top category — that would bill the part a second way, through a
// roof-carving appurtenance footprint. Page 2 never offers one; a file that carries one is refused.
const CHIMNEY_TOP_OTHER_REFUSED = ['FLUE_CAP', 'CHIMNEY_CHASE_COVER', 'CHIMNEY_SHROUD', 'RAIN_CAP', 'RAIN_CAP_COLLAR'];
const isChimneyTopOther = (kind, cat) => String(kind || '').trim().toUpperCase() === 'OTHER'
  && CHIMNEY_TOP_OTHER_REFUSED.includes(String(cat || '').trim().toUpperCase());
const LEGACY_MATERIAL_SELECTION_KEYS = ['predominant_system_id', 'facet_systems', 'shake_measurements',
                                        'shakeMeasurements', 'shake_profile'];
const EVIDENCE_KEYS = ['photos', 'attachments'];

function sameStringSet(a, b) {
  const x = Array.from(new Set((a || []).map(String))).sort();
  const y = Array.from(new Set((b || []).map(String))).sort();
  return x.length === y.length && x.every((v, i) => v === y[i]);
}

function checkSelection(sel, xmlText) {
  const where = 'the confirmed roof selection';
  const legacy = LEGACY_MATERIAL_SELECTION_KEYS.filter((k) => k in sel);
  if (legacy.length) fail('This claim file is not valid — ' + where + ' carries a second material authority (' + legacy.join(', ') + ').');
  const missing = SELECTION_REQUIRED.filter((k) => !(k in sel));
  if (missing.length) fail('This claim file is incomplete — ' + where + ' is missing ' + missing.join(', ') + '.');
  const extra = Object.keys(sel).filter((k) => !SELECTION_REQUIRED.includes(k) && !SELECTION_OPTIONAL.includes(k));
  if (extra.length) fail('This claim file is not valid — ' + where + ' carries unexpected fields (' + extra.join(', ') + ').');
  for (const k of SELECTION_ARRAYS.concat(['appurtenance_reviews'])) {
    if (!(k in sel)) continue;
    if (!Array.isArray(sel[k]) || sel[k].some((r) => !isObj(r))) {
      fail('This claim file is not valid — ' + where + ': ' + k + ' must be a list of records.');
    }
  }
  if ('appurtenance_components' in sel && (!Array.isArray(sel.appurtenance_components) || !sel.appurtenance_components.length
      || sel.appurtenance_components.some((r) => !isObj(r) || canonical(Object.keys(r).sort()) !== canonical(COMPONENT_ROW_KEYS.slice().sort())))) {
    fail('This claim file is not valid — ' + where + ': appurtenance_components must be a non-empty list of rain-cap records.');
  }
  if ('chimney_top_components' in sel && (!Array.isArray(sel.chimney_top_components) || !sel.chimney_top_components.length
      || sel.chimney_top_components.some((r) => !isObj(r) || canonical(Object.keys(r).sort()) !== canonical(CHIMNEY_TOP_ROW_KEYS.slice().sort())))) {
    fail('This claim file is not valid — ' + where + ': chimney_top_components must be a non-empty list of chimney-top records.');
  }
  if ('field_repairs' in sel && (!Array.isArray(sel.field_repairs) || !sel.field_repairs.length                // FRAME MB-01b R4b r1
      || !sel.field_repairs.every(isFieldRepairRow)
      || new Set(sel.field_repairs.map((r) => r.repair_id)).size !== sel.field_repairs.length)) {
    fail('This claim file is not valid — ' + where + ': field_repairs must be a non-empty list of field-repair records.');
  }
  if ('wall_runs' in sel && (!Array.isArray(sel.wall_runs) || !sel.wall_runs.length                          // FRAME MB-01b R5a r1
      || !sel.wall_runs.every(isWallRunRow)
      || new Set(sel.wall_runs.map((r) => r.line_id)).size !== sel.wall_runs.length)) {
    fail('This claim file is not valid — ' + where + ': wall_runs must be a non-empty list of wall-run answer records, one per wall run.');
  }
  if ('application_methods' in sel && (!Array.isArray(sel.application_methods) || !sel.application_methods.length  // Q4-EDGE r1
      || !sel.application_methods.every(isApplicationMethodRow)
      || new Set(sel.application_methods.map((r) => r.face_id)).size !== sel.application_methods.length)) {
    fail('This claim file is not valid — ' + where + ': application_methods must be a non-empty list of confirmed application-method records, one per facet.');
  }
  if ('edge_assemblies' in sel && (!Array.isArray(sel.edge_assemblies) || !sel.edge_assemblies.length          // Q4-EDGE r1
      || !sel.edge_assemblies.every(isEdgeAssemblyRow)
      || new Set(sel.edge_assemblies.map((r) => r.line_id)).size !== sel.edge_assemblies.length)) {
    fail('This claim file is not valid — ' + where + ': edge_assemblies must be a non-empty list of confirmed edge-assembly records, one per run.');
  }
  if ('valley_assemblies' in sel && (!Array.isArray(sel.valley_assemblies) || !sel.valley_assemblies.length    // Q2-VALLEY r1
      || !sel.valley_assemblies.every(isValleyAssemblyRow)
      || new Set(sel.valley_assemblies.map((r) => r.run_id)).size !== sel.valley_assemblies.length
      || new Set(sel.valley_assemblies.flatMap((r) => r.line_ids)).size
         !== sel.valley_assemblies.reduce((n, r) => n + r.line_ids.length, 0))) {
    fail('This claim file is not valid — ' + where + ': valley_assemblies must be a non-empty list of confirmed valley-assembly records, one per run, each valley line in one run.');
  }
  if ('layer_stacks' in sel) {                                                                                  // Q5-LAYERS r1
    const ls = sel.layer_stacks;
    const ok = Array.isArray(ls) && ls.length > 0 && ls.every(isLayerStackRow)
      && new Set(ls.map((r) => r.assignment_id)).size === ls.length
      && ['GROUP', 'OVERRIDE'].every((k) => {
        const f = ls.filter((r) => r.kind === k).flatMap((r) => r.facets.map((x) => x.face_id));
        return new Set(f).size === f.length; });
    if (!ok) fail('This claim file is not valid — ' + where + ': layer_stacks must be a non-empty list of confirmed layer-stack records, one per assignment, each facet in at most one group and at most one override.');
  }
  if ('field_repair_groups' in sel && (!Array.isArray(sel.field_repair_groups) || !sel.field_repair_groups.length  // FRAME MB-01b R4b r1
      || !sel.field_repair_groups.every(isFieldRepairGroupRow)
      || new Set(sel.field_repair_groups.map((g) => g.group_id)).size !== sel.field_repair_groups.length)) {
    fail('This claim file is not valid — ' + where + ': field_repair_groups must be a non-empty list of field-repair decision records.');
  }
  if ('localized_transition_repairs' in sel && (!Array.isArray(sel.localized_transition_repairs)       // FRAME MB-01b OS-LOCAL r1
      || !sel.localized_transition_repairs.length || !sel.localized_transition_repairs.every(isLocalTransitionRow)
      || new Set(sel.localized_transition_repairs.map((r) => r.repair_id)).size !== sel.localized_transition_repairs.length)) {
    fail('This claim file is not valid — ' + where + ': localized_transition_repairs must be a non-empty list of localized pitch-break repair records, one per repair.');
  }
  if ('repair_patch_clusters' in sel && (!Array.isArray(sel.repair_patch_clusters) || !sel.repair_patch_clusters.length
      || sel.repair_patch_clusters.some((r) => !isObj(r)
        || canonical(Object.keys(r).sort()) !== canonical(REPAIR_PATCH_ROW_KEYS.slice().sort())
        || typeof r.cluster_id !== 'string' || !r.cluster_id || typeof r.host_face_id !== 'string' || !r.host_face_id
        || !Array.isArray(r.members) || r.members.length < 2 || !r.members.every(isPatchMember)
        || !isFiniteNum(r.x) || !isFiniteNum(r.y) || !isFiniteNum(r.width) || !isFiniteNum(r.height)
        || !(r.width > 0) || !(r.height > 0)))) {
    fail('This claim file is not valid — ' + where + ': repair_patch_clusters must be a non-empty list of combined-repair-patch records.');
  }
  for (const r of (sel.appurtenances || []).concat(sel.user_appurtenance_repairs || [])) {     // FRAME AP-04c r1
    if (isObj(r) && isChimneyTopOther(r.kind_label, r.other_category)) {
      fail('This claim file is not valid — ' + where + ' gives an Other item the chimney-top category ' + String(r.other_category)
        + '; a chimney-top part is chosen on its chimney, never as a separate roof item.');
    }
    if (isObj(r) && lowSlopeCategoryOnOther(r.kind_label, r.other_category)) {                  // FRAME MB-01c / Q8-A r1
      fail('This claim file is not valid — ' + where + ' gives an Other item the shared low-slope category ' + String(r.other_category)
        + '; a drain, pitch pocket or custom pan is recorded as a shared low-slope object, never as a separate roof item.');
    }
  }
  // FRAME MB-01c / Q8-A r1: the shared low-slope records and their marker inventory travel TOGETHER, each a non-empty list of records
  // (every rule of the records themselves is the engine's, which refuses a bad one by name when the claim is built at load).
  if (('low_slope_components' in sel) !== ('low_slope_marker_inventory' in sel)
      || ('low_slope_components' in sel && (!Array.isArray(sel.low_slope_components) || !sel.low_slope_components.length
          || !sel.low_slope_components.every(isObj) || !Array.isArray(sel.low_slope_marker_inventory)
          || !sel.low_slope_marker_inventory.length || !sel.low_slope_marker_inventory.every(isObj)))) {
    fail('This claim file is not valid — ' + where + ': low_slope_components and low_slope_marker_inventory must be present together, '
      + 'each a non-empty list of records.');
  }
  for (const r of (sel.low_slope_components || [])) {                                         // FRAME MB-01c / Q8-A r1
    // FRAME MB-01c / Q8-B r1 (Stage A §6.3): the selection twin of an A-era identity-only SCUPPER / CURB record ({} facts) reads as
    // the full B record (snake_case, every answer unanswered), exactly as its snapshot twin does — never a confirmation, never billed
    if ((r.kind === 'SCUPPER' || r.kind === 'CURB') && isObj(r.facts) && Object.keys(r.facts).length === 0) {
      const e = lowSlopeBEmpty(r.kind);
      r.facts = {};
      for (const k of Object.keys(e)) r.facts[lowSlopeSnake(k)] = e[k];
    }
    // FRAME MB-01c / Q8-B D4: the exact r1c CURB selection form (no minimum_clearance_override_in) reads with the occupant default,
    // exactly as its snapshot twin does (lowSlopeCurbLegacy); any other shape is left for the engine to refuse by name.
    const _curbOld = LOW_SLOPE_FACT_KEYS.CURB.filter((k) => k !== 'minimumClearanceOverrideIn' && k !== 'woodRebuild')
      .map(lowSlopeSnake).sort().join(',');
    if (r.kind === 'CURB' && isObj(r.facts) && Object.keys(r.facts).sort().join(',') === _curbOld) {
      const camel = {};
      for (const k of LOW_SLOPE_FACT_KEYS.CURB) if (k !== 'minimumClearanceOverrideIn' && k !== 'woodRebuild') camel[k] = r.facts[lowSlopeSnake(k)];
      const g = Object.assign(lowSlopeCurbLegacy(camel), { woodRebuild: null });     // FRAME MB-01c / Q8-B D6: no rebuild takeoff
      r.facts = {};
      for (const k of LOW_SLOPE_FACT_KEYS.CURB) r.facts[lowSlopeSnake(k)] = g[k];
    }
    // FRAME MB-01c / Q8-B D6: the exact r1d / r1e CURB selection form (no wood_rebuild) reads with no rebuild takeoff, exactly as its
    // snapshot twin does; nothing else is changed (any other shape is left for the engine to refuse by name)
    const _curbR1e = LOW_SLOPE_FACT_KEYS.CURB.filter((k) => k !== 'woodRebuild').map(lowSlopeSnake).sort().join(',');
    if (r.kind === 'CURB' && isObj(r.facts) && Object.keys(r.facts).sort().join(',') === _curbR1e) {
      r.facts = Object.assign({}, r.facts, { wood_rebuild: null });
    }
    if (r.kind === 'CURB' && isObj(r.facts) && 'minimum_clearance_override_in' in r.facts
        && !lowSlopeCurbOverrideOk(r.facts.occupant_kind, r.facts.minimum_clearance_override_in)) {
      fail('This claim file is not valid — ' + where + ': shared low-slope curb ' + String(r.object_id) + ' sets a required minimum ('
        + String(r.facts.minimum_clearance_override_in) + ') that is not a number at or above the '
        + String(lowSlopeCurbDefaultMin(r.facts.occupant_kind)) + ' in minimum for its occupant.');
    }
    if (typeof r.binding === 'string' && r.binding !== '') {
      let parsed = null;
      try { parsed = JSON.parse(r.binding); } catch (e) { parsed = null; }
      if (!isObj(parsed) || lowSlopeCanonical(parsed) !== r.binding) {
        fail('This claim file is not valid — ' + where + ': shared low-slope object ' + String(r.object_id)
          + ' carries a binding that is not in canonical form.');
      }
    }
  }
  if ('excluded_facets' in sel && (!Array.isArray(sel.excluded_facets)
      || sel.excluded_facets.some((f) => typeof f !== 'string' || !f))) {
    fail('This claim file is not valid — ' + where + ': excluded_facets must be a list of facet ids.');
  }
  if (sel.eave_iws !== null && !isObj(sel.eave_iws)) fail('This claim file is not valid — ' + where + ': eave_iws must be a record or null.');
  if (sel.soffit_depth_in !== null && (typeof sel.soffit_depth_in !== 'number' || !Number.isFinite(sel.soffit_depth_in))) {
    fail('This claim file is not valid — ' + where + ': soffit_depth_in must be a number or null.');
  }
  if (sel.xml_text !== xmlText) fail('This claim file is inconsistent — ' + where + ' was made on a different measurement of the roof than the claim.');
}

function checkEvidence(ev) {
  const extra = Object.keys(ev).filter((k) => !EVIDENCE_KEYS.includes(k));
  if (extra.length) fail('This claim file is not valid — the report evidence carries unexpected fields (' + extra.join(', ') + ').');
  if ('photos' in ev) {
    if (!Array.isArray(ev.photos)) fail('This claim file is not valid — photos must be a list of photo references (name and caption), never image data.');
    for (const p of ev.photos) {
      const keys = isObj(p) ? Object.keys(p).sort() : ['?'];
      if (keys.join(',') !== 'caption,name' || typeof p.name !== 'string' || typeof p.caption !== 'string') {
        fail('This claim file is not valid — a photo must be exactly a name and a caption (photos are saved by reference only, never image data).');
      }
    }
  }
  if ('attachments' in ev) {
    if (!Array.isArray(ev.attachments)) fail('This claim file is not valid — attachments must be a list.');
    for (const a of ev.attachments) {
      const keys = isObj(a) ? Object.keys(a).sort() : ['?'];
      if (keys.join(',') !== 'included,label' || typeof a.label !== 'string' || typeof a.included !== 'boolean') {
        fail('This claim file is not valid — an attachment must be exactly a label and an included flag.');
      }
    }
  }
}

// ======================================================================= page 2's workbench snapshot (ARC-03a r2)
// state.page2Restore is page 2's RAW workbench (page2.html savePage2RestoreSnapshot), which page 2 deserialises
// (restorePage2FromSnapshot) and from which it rebuilds the selection (buildUiSelection) when the user goes back to it.
// A loaded file may therefore only carry a snapshot that (a) page 2 can read without an exception and (b) rebuilds
// EXACTLY the confirmed selection — projectConfig.selection, the one authority. Anything else is refused before any
// write. Two levels, both before the commit:
//   decodeClaimObject  -> readSnapshot + snapshotMatchesSelection: every field's shape, and every relation to the
//                         confirmed selection that needs no geometry (valley picks, transition facts, ridge vents,
//                         high-slope / replaced / excluded facets, repair-event definitions, user items, review keys,
//                         eave ice & water).
//   verifyClaimLayout  -> on page 1, with the roof layout THE bridge builds from the file's own XML: every id in the
//                         snapshot is on this roof, and the selection page 2 would rebuild from it on this roof — valley
//                         intersections vs notches, appurtenance rows with their hosts, labels and chimney sizes, user
//                         rows, replaced-slope labels — equals the confirmed selection.
// No geometry is computed here: every geometric fact is read from the bridge's layout, as page 2 reads it.
const SNAPSHOT_KEYS = ['xmlText', 'computeMode', 'shakeMeasurements', 'nextUserAppNumber', 'selectedValleys',
                       'penetrationDefinitions', 'transitionRepairs', 'appurtGroups', 'appurtSizes', 'ridgeVents',
                       'highSlopeFacets', 'noHighSlope', 'replacedFacets', 'predominantSystem', 'facetSystems',
                       'excludedFacets', 'userAppurtenances', 'reviewConfirmations', 'eaveIws', 'savedAt',
                       'patchClusters', 'fieldRepairs', 'fieldRepairGroups', 'transitionWidths',
                       'wallRuns', 'transitionSplices',
                       'transitionMixed', 'applicationMethods', 'edgeAssemblies', 'valleyAssemblies',
                       'layerStacks', 'localTransitionRepairs',
                       'lowSlopeComponents', 'lowSlopeMarkerInventory'];   // FRAME MB-01b R5a r1 / R3a-OS r1 / R3c r1 / Q4-EDGE r1 / Q2-VALLEY r1 / Q5-LAYERS r1 / OS-LOCAL r1: each optional (below)
// ^ lowSlopeComponents / lowSlopeMarkerInventory (FRAME MB-01c / Q8-A r1): optional, present together only with a shared low-slope object.
// ^ localTransitionRepairs (FRAME MB-01b OS-LOCAL r1): optional, present only with a localized pitch-break repair; read with page 2's
//   own reader (readLocalTransitionEntry), exactly, never repaired.
// ^ applicationMethods / edgeAssemblies (FRAME MB-01b Q4-EDGE r1): optional, present only with a confirmed application method /
//   a confirmed edge-assembly answer; read with page 2's own readers, exactly, never repaired.
// ^ wallRuns (FRAME MB-01b R5a r1): optional, present only with a wall-run answer; transitionSplices (FRAME MB-01b R3a-OS r1):
//   optional, present only with a one-sided splice answer; transitionMixed (FRAME MB-01b R3c r1): optional, present only with a
//   mixed MODBIT / wood-shake transition answer.
// ^ transitionWidths (FRAME MB-01b R3a r1): optional, present only with a pitch-break reinforcement width answer.
// ^ patchClusters (FRAME MB-01b R4a r1): optional, present only with a patch; fieldRepairs / fieldRepairGroups (FRAME MB-01b
//   R4b r1): optional, present only with a field repair / a field-repair decision
const USER_APP_KEYS = ['designator', 'hostFacetId', 'type', 'repairEvent', 'shape', 'width', 'height', 'sharedPoint',
                       'localPosition', 'confirmed', 'lastCarvedSF', 'otherLabel', 'otherCategory',
                       'rainCap', 'collar',                  // FRAME AP-04b r2: optional, present together only
                       'chimneyTop'];                        // FRAME AP-04c r1: optional, present only with a part
const USER_APP_REQUIRED = ['designator', 'hostFacetId', 'type', 'repairEvent', 'shape', 'sharedPoint', 'confirmed'];
const PENETRATION_DEFINITION_KEYS = ['type', 'repairEvent', 'otherLabel', 'otherCategory', 'operation',
                                     'rainCap', 'collar',    // FRAME AP-04b r2: optional, present together only
                                     'chimneyTop'];          // FRAME AP-04c r1: optional, present only with a part

// ---- page2.html's own readers, copied VERBATIM (claim_import_integrity_regression.py compares the source text, so a
// change on page 2 that is not made here fails the suite instead of drifting).
const TRANSITION_METAL = ['EXPOSED', 'CONCEALED', 'NONE', 'MEMBRANE', 'UNKNOWN'];
const POINT_APPURTENANCE_TYPES = ['PIPE', 'TURTLE', 'TURBINE', 'POWER_VENT', 'VENT_CAP', 'PIPE_6', 'PIPE_8'];
const FIELD_REPAIR_TYPES = ['FULL_DEPTH', 'CAP_REPLACEMENT', 'CAP_OVERLAY'];   // FRAME MB-01b R4b r1
    function readTransitionFact(v) {
      const o = (v && typeof v === 'object') ? v : {};
      let metal = (typeof o.metal === 'string' && o.metal) ? o.metal : null;
      if (metal !== null && !TRANSITION_METAL.includes(metal)) return null;
      if (metal === null && o.exposed === true) metal = 'EXPOSED';
      if (metal === null) return null;
      if (o.damaged === true && metal !== 'EXPOSED') return null;
      return { metal, damaged: metal === 'EXPOSED' && o.damaged === true };
    }
    // FRAME MB-01b R3a r1: page 2's pitch-break width reader and the transition-row builder, copied VERBATIM (the R3a
    // regression compares the text) — a saved claim's width answers are read and rebuilt exactly as page 2 does.
    const TRANSITION_WIDTH_KEYS = ['reinforcement_width_in', 'reinforcement_width_confirmed', 'reinforcement_host',
                                   'reinforcement_system', 'reinforcement_mode'];
    function readTransitionWidth(v) {
      const o = (v && typeof v === 'object' && !Array.isArray(v)) ? v : null;
      if (!o || Object.keys(o).some((k) => !TRANSITION_WIDTH_KEYS.includes(k))) return null;
      const w = o.reinforcement_width_in;
      if (typeof w !== 'number' || !Number.isFinite(w) || w < 12 || w > 18) return null;
      if (typeof o.reinforcement_width_confirmed !== 'boolean') return null;
      if (typeof o.reinforcement_host !== 'string' || !o.reinforcement_host) return null;
      if (typeof o.reinforcement_system !== 'string' || !o.reinforcement_system) return null;
      // FRAME MB-01b R3a-OS r1: optional — the one-sided mode the width was given for (absent = both facets replaced, the
      // canonical R3a r1 shape; any other value, an explicit 'BOTH' included, is unreadable)
      if ('reinforcement_mode' in o && o.reinforcement_mode !== 'LOWER_ONLY' && o.reinforcement_mode !== 'UPPER_ONLY') return null;
      const out = { reinforcement_width_in: w, reinforcement_width_confirmed: o.reinforcement_width_confirmed,
                    reinforcement_host: o.reinforcement_host, reinforcement_system: o.reinforcement_system };
      if ('reinforcement_mode' in o) out.reinforcement_mode = o.reinforcement_mode;
      return out;
    }
    // FRAME MB-01b R3a-OS r1 — THE ONE READER of a stored one-sided pitch-break splice answer (page 2's state, the snapshot and —
    // copied verbatim — the claim codec). It rides on the run's LEAD edge row as additive keys the engine reads separately
    // (transition_events §1h): the binding the engine echoed (break, run, facets, covering, mode, ends, geometry), whether the
    // retained membrane is sound / dry / compatible, and the rake drip-edge answer. Shape only — the engine decides stale /
    // pending / held; anything else reads as null (the codec refuses such a file).
    const TRANSITION_SPLICE_KEYS = ['splice_binding', 'splice_retained_suitable', 'splice_rake_metal'];
    const TRANSITION_SPLICE_METAL = ['CUT_AND_REPLACE', 'NOT_PRESENT', 'UNKNOWN'];
    function readTransitionSplice(v) {
      const o = (v && typeof v === 'object' && !Array.isArray(v)) ? v : null;
      if (!o || Object.keys(o).some((k) => !TRANSITION_SPLICE_KEYS.includes(k))) return null;
      if (typeof o.splice_binding !== 'string' || !o.splice_binding) return null;
      if ('splice_retained_suitable' in o && typeof o.splice_retained_suitable !== 'boolean') return null;
      if ('splice_rake_metal' in o && !TRANSITION_SPLICE_METAL.includes(o.splice_rake_metal)) return null;
      if (!('splice_retained_suitable' in o) && !('splice_rake_metal' in o)) return null;
      const out = { splice_binding: o.splice_binding };
      if ('splice_retained_suitable' in o) out.splice_retained_suitable = o.splice_retained_suitable;
      if ('splice_rake_metal' in o) out.splice_rake_metal = o.splice_rake_metal;
      return out;
    }
    // FRAME MB-01b R3c r1 — THE ONE READER of a stored mixed MODBIT / wood-shake transition answer (page 2's state, the snapshot
    // and — copied verbatim — the claim codec). It rides on the run's LEAD edge row as additive keys the engine reads separately
    // (transition_events §1j): the binding the engine echoed (run, facets, coverings, mode, profile, ends, geometry), the
    // shake-only membrane answer, the membrane-only R&R / suitability answers, the 20 in metal override and the confirmed strip
    // width. Shape only — the engine decides stale / pending / held per mode; anything else reads as null (the codec refuses it).
    const TRANSITION_MIXED_KEYS = ['mixed_binding', 'mixed_membrane_untouched', 'mixed_courses_rr', 'mixed_host_suitable',
                                   'mixed_metal_width_in', 'mixed_strip_width_in', 'mixed_strip_width_confirmed'];
    function readTransitionMixed(v) {
      const o = (v && typeof v === 'object' && !Array.isArray(v)) ? v : null;
      if (!o || Object.keys(o).some((k) => !TRANSITION_MIXED_KEYS.includes(k))) return null;
      if (typeof o.mixed_binding !== 'string' || !o.mixed_binding) return null;
      for (const k of ['mixed_membrane_untouched', 'mixed_courses_rr', 'mixed_host_suitable', 'mixed_strip_width_confirmed']) {
        if (k in o && typeof o[k] !== 'boolean') return null;
      }
      if ('mixed_metal_width_in' in o && o.mixed_metal_width_in !== 14 && o.mixed_metal_width_in !== 20) return null;
      if ('mixed_strip_width_in' in o) {
        const w = o.mixed_strip_width_in;
        if (typeof w !== 'number' || !Number.isFinite(w) || w < 12 || w > 18) return null;
      }
      if ('mixed_strip_width_confirmed' in o && !('mixed_strip_width_in' in o)) return null;
      if (Object.keys(o).length < 2) return null;
      const out = { mixed_binding: o.mixed_binding };
      for (const k of TRANSITION_MIXED_KEYS) if (k !== 'mixed_binding' && k in o) out[k] = o[k];
      return out;
    }
    function transitionRowsFromWorkbench(factEntries, widthEntries, spliceEntries, mixedEntries) {
      const rows = [];
      const at = new Map();
      for (const [edge_id, a] of factEntries) {
        const f = readTransitionFact(a);
        if (!f) continue;
        const row = { edge_id: String(edge_id), ...f };
        at.set(String(edge_id), row);
        rows.push(row);
      }
      for (const [edge_id, v] of widthEntries) {
        const w = readTransitionWidth(v);
        if (!w) continue;
        const row = at.get(String(edge_id));
        if (row) Object.assign(row, w);
        else { const nr = { edge_id: String(edge_id), ...w }; at.set(String(edge_id), nr); rows.push(nr); }
      }
      for (const [edge_id, v] of (spliceEntries || [])) {
        const sp = readTransitionSplice(v);
        if (!sp) continue;
        const row = at.get(String(edge_id));
        if (row) Object.assign(row, sp);
        else { const nr = { edge_id: String(edge_id), ...sp }; at.set(String(edge_id), nr); rows.push(nr); }
      }
      for (const [edge_id, v] of (mixedEntries || [])) {          // FRAME MB-01b R3c r1
        const mx = readTransitionMixed(v);
        if (!mx) continue;
        const row = at.get(String(edge_id));
        if (row) Object.assign(row, mx);
        else { const nr = { edge_id: String(edge_id), ...mx }; at.set(String(edge_id), nr); rows.push(nr); }
      }
      return rows;
    }
    function isPowerVentType(type) {
      return String(type || '').toUpperCase() === 'POWER_VENT';
    }
    function isDimensionedAppurtenanceType(type) {
      return !POINT_APPURTENANCE_TYPES.includes(String(type || '').toUpperCase());
    }
    function isUserAppComplete(item) {
      if (!item || !item.type || (item.repairEvent !== true && item.repairEvent !== false) || !item.hostFacetId || !item.confirmed) return false;
      // OTHER must carry the user's label before it counts as defined (see isPenetrationDefined).
      if (String(item.type).toUpperCase() === 'OTHER' && !String(item.otherLabel || '').trim()) return false;
      if (isDimensionedAppurtenanceType(item.type)) {
        // FRAME AP-04c r1: a hand chimney whose flashing is NOT repaired and that carries chimney-top parts needs no footprint
        if (String(item.type).toUpperCase() === 'CHIMNEY' && item.repairEvent === false && item.chimneyTop !== undefined) return true;
        return Number(item.width) > 0 && Number(item.height) > 0;
      }
      return true;
    }
    function suggestSizeFromArea(areaSF) {
      const a = Number(areaSF) || 0;
      if (a <= 4.0) return 'S';
      if (a <= 8.0) return 'A';
      return 'L';                       // anything above 8.0 — including above 10.0 — is Large
    }
    function typeDisplayLabel(value, otherLabel) {
      // The user's own label is what shows for an OTHER item — never the raw word "OTHER".
      if (String(value || '').toUpperCase() === 'OTHER' && otherLabel && String(otherLabel).trim()) {
        return String(otherLabel).trim();
      }
      const map = { CHIMNEY: 'Chimney', SKYLIGHT: 'Skylight', PIPE: 'Pipe jack',
                    TURTLE: 'Box / turtle vent', TURBINE: 'Turbine vent',
                    POWER_VENT: 'Power attic vent', VENT_CAP: 'Exhaust cap',
                    PIPE_6: 'Pipe jack — 6 in', PIPE_8: 'Pipe jack — 8 in', OTHER: 'Other' };
      return map[String(value || '').toUpperCase()] || String(value || 'Appurtenance');
    }
    function naturalCompare(a, b) {
      return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: 'base' });
    }
    const RAIN_CAP_SIZES = { PIPE_6: [5, 6], PIPE_8: [8] };
    function rainCapSizesFor(type) {
      return RAIN_CAP_SIZES[String(type || '').toUpperCase()] || [];
    }
    function readRainCapChoice(type, rainCap, collar) {
      // -> null (no cap chosen), { rainCap, collar } (a valid choice), or false (an invalid stored choice)
      if (rainCap === undefined && collar === undefined) return null;
      if (!Number.isInteger(rainCap) || !rainCapSizesFor(type).includes(rainCap) || typeof collar !== 'boolean') return false;
      return { rainCap, collar };
    }
    function rainCapRowsFromWorkbench(defEntries, items, xmlHost) {
      // One row per DEFINED marker with a valid cap: XML markers (type + repair answer) by id, then complete hand items.
      const rows = [];
      const defs = Array.from(defEntries || []).sort((a, b) => naturalCompare(a[0], b[0]));
      for (const [id, d] of defs) {
        if (!d || !d.type || (d.repairEvent !== true && d.repairEvent !== false)) continue;
        const c = readRainCapChoice(d.type, d.rainCap, d.collar);
        if (!c) continue;
        rows.push({ marker_id: String(id), source: 'XML', host_face_id: xmlHost(String(id)),
                    jack_type: String(d.type).toUpperCase(), rain_cap: c.rainCap, collar: c.collar });
      }
      for (const it of (items || []).filter(isUserAppComplete)) {
        const c = readRainCapChoice(it.type, it.rainCap, it.collar);
        if (!c) continue;
        rows.push({ marker_id: String(it.designator), source: 'USER', host_face_id: String(it.hostFacetId),
                    jack_type: String(it.type).toUpperCase(), rain_cap: c.rainCap, collar: c.collar });
      }
      return rows;
    }
    const CHIMNEY_VENT_CAP_SIZES = [5, 6, 8];
    function readChimneyTop(type, ct) {
      // -> null (no chimney-top part), a normalized roster, or false (an invalid stored value — never repaired here)
      if (ct === undefined) return null;
      if (String(type || '').toUpperCase() !== 'CHIMNEY' || !ct || typeof ct !== 'object' || Array.isArray(ct)) return false;
      if (Object.keys(ct).sort().join(',') !== 'chaseCover,flueCaps,shroud,ventCaps') return false;
      if (!Number.isSafeInteger(ct.flueCaps) || ct.flueCaps < 0) return false;
      if (typeof ct.chaseCover !== 'boolean' || typeof ct.shroud !== 'boolean' || !Array.isArray(ct.ventCaps)) return false;
      const ventCaps = [];
      for (const v of ct.ventCaps) {
        if (!v || typeof v !== 'object' || Array.isArray(v) || Object.keys(v).sort().join(',') !== 'collar,rainCap') return false;
        if (!Number.isInteger(v.rainCap) || !CHIMNEY_VENT_CAP_SIZES.includes(v.rainCap) || typeof v.collar !== 'boolean') return false;
        ventCaps.push({ rainCap: v.rainCap, collar: v.collar });
      }
      if (ct.flueCaps === 0 && !ct.chaseCover && !ct.shroud && !ventCaps.length) return false;   // no part = no field
      return { flueCaps: ct.flueCaps, chaseCover: ct.chaseCover, shroud: ct.shroud, ventCaps };
    }
    function chimneyTopRowsFromWorkbench(defEntries, items, xmlHost, groupOf) {
      // One row per DEFINED chimney marker with chimney-top parts: XML markers (type + repair answer) by id, then complete
      // hand items. The group is the marker's "same physical chimney" link (its own id when unlinked).
      const rows = [];
      const row = (id, source, host, c) => ({ marker_id: id, source, host_face_id: host, group: groupOf(id) || id,
        flue_caps: c.flueCaps, chase_cover: c.chaseCover, shroud: c.shroud,
        vent_caps: c.ventCaps.map((v) => ({ rain_cap: v.rainCap, collar: v.collar })), operation: 'R_AND_R' });
      const defs = Array.from(defEntries || []).sort((a, b) => naturalCompare(a[0], b[0]));
      for (const [id, d] of defs) {
        if (!d || !d.type || (d.repairEvent !== true && d.repairEvent !== false)) continue;
        const c = readChimneyTop(d.type, d.chimneyTop);
        if (!c) continue;
        rows.push(row(String(id), 'XML', xmlHost(String(id)), c));
      }
      for (const it of (items || []).filter(isUserAppComplete)) {
        const c = readChimneyTop(it.type, it.chimneyTop);
        if (!c) continue;
        rows.push(row(String(it.designator), 'USER', String(it.hostFacetId), c));
      }
      return rows;
    }
    function patchMemberSignature(source, markerId, defEntries, items) {
      // FRAME MB-01b R4a r1: what a combined repair patch's member IS — its kind, host, position, size, type, repair
      // answer and operation. A confirmed patch is carried forward only while every member's signature is unchanged.
      if (source === 'XML') {
        const hit = Array.from(defEntries || []).find((e) => String(e[0]) === String(markerId));
        if (!hit || !hit[1] || !hit[1].type) return null;
        const d = hit[1];
        return JSON.stringify(['XML', String(markerId), String(d.type).toUpperCase(), d.repairEvent === true,
          String(d.operation || '').toUpperCase(), String(d.otherCategory || '').trim()]);
      }
      const it = (items || []).find((x) => x && x.designator === markerId);
      if (!it || !isUserAppComplete(it) || !it.localPosition) return null;
      return JSON.stringify(['USER', String(markerId), String(it.hostFacetId), String(it.type || '').toUpperCase(),
        it.repairEvent === true, String(it.shape), Number(it.localPosition.x), Number(it.localPosition.y),
        Number(it.width) || 0, Number(it.height) || 0, String(it.otherCategory || '').trim()]);
    }
    function patchClusterRowsFromWorkbench(clusterEntries, defEntries, items) {
      // FRAME MB-01b R4a r1: one row per CONFIRMED combined repair patch whose members are all unchanged since it was
      // confirmed. An unconfirmed or stale rectangle is never sent (the engine then holds the overlap by name).
      const defs = Array.from(defEntries || []);
      const rows = [];
      const entries = Array.from(clusterEntries || []).sort((a, b) => naturalCompare(a[0], b[0]));
      for (const [cid, c] of entries) {
        if (!c || c.confirmed !== true || !Array.isArray(c.members) || c.members.length < 2) continue;
        const sigs = (c.memberSigs && typeof c.memberSigs === 'object') ? c.memberSigs : {};
        const stale = c.members.some((m) => {
          const now = patchMemberSignature(m.source, m.marker_id, defs, items);
          return now === null || now !== sigs[String(m.source) + ':' + String(m.marker_id)];
        });
        if (stale) continue;
        rows.push({ cluster_id: String(cid), host_face_id: String(c.hostFacetId),
          members: c.members.map((m) => ({ source: String(m.source), marker_id: String(m.marker_id) })),
          x: Number(c.x), y: Number(c.y), width: Number(c.width), height: Number(c.height) });
      }
      return rows;
    }
    // FRAME MB-01b R4b r1: the field-repair readers — a saved claim's field repairs read exactly as page 2's
    function isFieldRepairComplete(r) {
      return Boolean(r && r.confirmed === true && FIELD_REPAIR_TYPES.includes(r.repairType) && r.hostFacetId
        && Number.isFinite(Number(r.x)) && Number.isFinite(Number(r.y)) && Number(r.width) > 0 && Number(r.height) > 0
        && (r.repairType === 'FULL_DEPTH' ? r.suitability === null
          : (r.suitability === true || r.suitability === false || r.suitability === null)));
    }
    function fieldRepairSignature(id, repairEntries) {
      const hit = Array.from(repairEntries || []).find((e) => String(e[0]) === String(id));
      const r = hit && hit[1];
      if (!r || !isFieldRepairComplete(r)) return null;
      return JSON.stringify([String(id), String(r.hostFacetId), String(r.repairType), Number(r.x), Number(r.y),
        Number(r.width), Number(r.height), r.suitability]);
    }
    function fieldRepairRowsFromWorkbench(repairEntries) {
      const rows = [];
      for (const [id, r] of Array.from(repairEntries || []).sort((a, b) => naturalCompare(a[0], b[0]))) {
        if (!isFieldRepairComplete(r)) continue;
        rows.push({ repair_id: String(id), host_face_id: String(r.hostFacetId), repair_type: String(r.repairType),
          x: Number(r.x), y: Number(r.y), width: Number(r.width), height: Number(r.height),
          suitability_confirmed: r.repairType === 'FULL_DEPTH' ? null : r.suitability });
      }
      return rows;
    }
    function fieldRepairGroupRowsFromWorkbench(groupEntries, repairEntries) {
      const repairs = Array.from(repairEntries || []);
      const rows = [];
      for (const [gid, g] of Array.from(groupEntries || []).sort((a, b) => naturalCompare(a[0], b[0]))) {
        if (!g || g.confirmed !== true || !Array.isArray(g.members) || g.members.length < 2) continue;
        const sigs = (g.memberSigs && typeof g.memberSigs === 'object') ? g.memberSigs : {};
        if (g.members.some((m) => { const now = fieldRepairSignature(m, repairs); return now === null || now !== sigs[String(m)]; })) continue;
        const keep = g.decision === 'KEEP_SEPARATE';
        rows.push({ group_id: String(gid), host_face_id: String(g.hostFacetId), members: g.members.map(String),
          decision: String(g.decision), x: keep ? null : Number(g.x), y: keep ? null : Number(g.y),
          width: keep ? null : Number(g.width), height: keep ? null : Number(g.height) });
      }
      return rows;
    }
    // FRAME MB-01b R5a r1: the wall-run readers — a saved claim's wall-run answers read exactly as page 2's
    const WALL_TERMINATIONS = ['BAR', 'COUNTERFLASHING', 'BOTH', 'NONE'];
    const WALL_CANT_TREATMENTS = ['R_AND_R', 'RETAIN', 'INSTALL', 'NOT_REQUIRED'];
    const WALL_DESIGNATIONS = ['ORDINARY', 'PARAPET', 'UNSUPPORTED'];
    // FRAME MB-01b R5b r1: the parapet record (K2) of a PARAPET wall-run answer — read strictly (exact keys, typed values, one
    // vocabulary, branch fields null outside their branch); null when it is not a well-formed record. Section geometry (grid,
    // coverage of the run) is the engine's to judge and to hold by name; a dimension must be a positive 0.01-grid number.
    const PARAPET_KEYS = ['sections', 'termination', 'coping_operation', 'coping_coverage', 'coping_top_width_in',
      'coping_top_width_confirmed', 'wrap_top_width_in', 'wrap_top_width_confirmed', 'wrap_exterior_drop_in', 'cant_existing',
      'cant', 'cant_confirmed'];
    const PARAPET_SECTION_KEYS = ['start_ft', 'end_ft', 'start_height_ft', 'end_height_ft'];
    const PARAPET_TERMINATIONS = ['COPING', 'WRAP'];
    const PARAPET_COPING_OPERATIONS = ['D_AND_R', 'R_AND_R'];
    const PARAPET_COPING_COVERAGES = ['INSIDE_ONLY', 'INSIDE_AND_TOP'];
    function readParapetEntry(p) {
      const exact = (o, keys) => !!o && typeof o === 'object' && !Array.isArray(o)
        && Object.keys(o).sort().join('|') === keys.slice().sort().join('|');
      const num = (x) => typeof x === 'number' && Number.isFinite(x);
      const dim = (x) => num(x) && x > 0 && Math.abs(x * 100 - Math.round(x * 100)) <= 1e-6;
      const en = (x, list) => x === null || list.includes(x);
      const yn = (x) => x === null || x === true || x === false;
      if (!exact(p, PARAPET_KEYS) || !Array.isArray(p.sections)) return null;
      const sections = [];
      for (const s of p.sections) {
        if (!exact(s, PARAPET_SECTION_KEYS) || !PARAPET_SECTION_KEYS.every((k) => num(s[k]))) return null;
        sections.push({ start_ft: s.start_ft, end_ft: s.end_ft, start_height_ft: s.start_height_ft, end_height_ft: s.end_height_ft });
      }
      if (!en(p.termination, PARAPET_TERMINATIONS) || !en(p.coping_operation, PARAPET_COPING_OPERATIONS)
        || !en(p.coping_coverage, PARAPET_COPING_COVERAGES) || !en(p.cant, WALL_CANT_TREATMENTS)) return null;
      if (![p.coping_top_width_confirmed, p.wrap_top_width_confirmed, p.cant_existing, p.cant_confirmed].every(yn)) return null;
      if (!['coping_top_width_in', 'wrap_top_width_in', 'wrap_exterior_drop_in'].every((k) => p[k] === null || dim(p[k]))) return null;
      if (p.termination !== 'COPING' && [p.coping_operation, p.coping_coverage, p.coping_top_width_in,
        p.coping_top_width_confirmed].some((x) => x !== null)) return null;
      if (p.termination !== 'WRAP' && [p.wrap_top_width_in, p.wrap_top_width_confirmed,
        p.wrap_exterior_drop_in].some((x) => x !== null)) return null;
      if (p.coping_coverage !== 'INSIDE_AND_TOP' && (p.coping_top_width_in !== null || p.coping_top_width_confirmed !== null)) return null;
      if (p.coping_top_width_confirmed === true && p.coping_top_width_in === null) return null;
      if (p.wrap_top_width_confirmed === true && p.wrap_top_width_in === null) return null;
      if (p.cant !== null && (p.cant_existing === null || (['R_AND_R', 'RETAIN'].includes(p.cant)) !== (p.cant_existing === true))) return null;
      if (p.cant_confirmed !== null && !['RETAIN', 'NOT_REQUIRED'].includes(p.cant)) return null;
      const out = {};
      for (const k of PARAPET_KEYS) out[k] = k === 'sections' ? sections : p[k];
      return out;
    }
    function readWallRunEntry(v) {
      const o = (v && typeof v === 'object') ? v : null;
      if (!o || typeof o.hostFacetId !== 'string' || !o.hostFacetId) return null;
      const opt = (x, list) => (x === null || x === undefined) ? null : (list.includes(x) ? x : undefined);
      const yn = (x) => (x === null || x === undefined) ? null : ((x === true || x === false) ? x : undefined);
      const r = { hostFacetId: o.hostFacetId, designation: opt(o.designation, WALL_DESIGNATIONS) || 'ORDINARY',
        termination: opt(o.termination, WALL_TERMINATIONS), cantExisting: yn(o.cantExisting),
        cant: opt(o.cant, WALL_CANT_TREATMENTS), cantConfirmed: yn(o.cantConfirmed) };
      if ([r.termination, r.cantExisting, r.cant, r.cantConfirmed].includes(undefined)) return null;
      if (o.designation !== undefined && o.designation !== null && !WALL_DESIGNATIONS.includes(o.designation)) return null;
      if (r.cant !== null && (r.cantExisting === null || (['R_AND_R', 'RETAIN'].includes(r.cant)) !== (r.cantExisting === true))) return null;
      if (r.cantConfirmed !== null && !['RETAIN', 'NOT_REQUIRED'].includes(r.cant)) return null;
      if (Object.prototype.hasOwnProperty.call(o, 'parapet')) {   // FRAME MB-01b R5b r1: only on a PARAPET answer
        const p = r.designation === 'PARAPET' ? readParapetEntry(o.parapet) : null;
        if (!p) return null;
        r.parapet = p;
      }
      return r;
    }
    function wallRunRowsFromWorkbench(wallEntries) {
      const rows = [];
      for (const [lid, v] of Array.from(wallEntries || []).sort((a, b) => naturalCompare(a[0], b[0]))) {
        const r = readWallRunEntry(v);
        if (!r) continue;
        const row = { line_id: String(lid), host_face_id: r.hostFacetId, designation: r.designation, termination: r.termination,
          cant: r.cant, cant_existing: r.cantExisting, cant_confirmed: r.cantConfirmed };
        if (r.parapet) row.parapet = r.parapet;                   // FRAME MB-01b R5b r1
        rows.push(row);
      }
      return rows;
    }
    // FRAME MB-01b Q4-EDGE r1: the edge-assembly readers (the claim codec keeps a character-for-character copy of the constants and
    // four functions below; mb01b_q4_edge_r1_regression.py compares them). Only a CONFIRMED answer is ever held, saved or sent:
    // an application method per facet (existing — a method or an explicit UNKNOWN — and the proposed method) and an edge
    // assembly per eave / rake run, bound to the run's host, structure, type, length and the proposed method it was confirmed on.
    const EDGE_METHODS = ['METHOD_1', 'METHOD_2'];
    const EDGE_METALS = ['DRIP_EDGE', 'GUTTER_APRON'];
    const EDGE_METAL_OPERATIONS = ['R_AND_R', 'INSTALL_ONLY'];
    const EDGE_STRIP_WIDTHS_IN = [6, 8];
    const APPLICATION_METHOD_ENTRY_KEYS = ['existing', 'proposed'];
    const EDGE_ASSEMBLY_ENTRY_KEYS = ['hostFacetId', 'structureId', 'edgeType', 'runLF', 'proposedMethod', 'method', 'metal',
      'metalOperation', 'stripWidthIn'];
    function readApplicationMethodEntry(o) {
      if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
      if (Object.keys(o).sort().join(',') !== APPLICATION_METHOD_ENTRY_KEYS.slice().sort().join(',')) return null;
      const txt = (v) => typeof v === 'string' && v.length > 0 && v === v.trim();
      if (!txt(o.existing) || !txt(o.proposed) || o.proposed === 'UNKNOWN') return null;
      return { existing: o.existing, proposed: o.proposed };
    }
    function applicationMethodRowsFromWorkbench(entries) {
      const rows = [];
      for (const [fid, v] of Array.from(entries || []).sort((a, b) => naturalCompare(a[0], b[0]))) {
        const r = readApplicationMethodEntry(v);
        if (!r || typeof fid !== 'string' || !fid || fid.includes('+')) continue;
        rows.push({ face_id: fid, existing: r.existing, proposed: r.proposed, confirmed: true });
      }
      return rows;
    }
    function readEdgeAssemblyEntry(o) {
      if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
      if (Object.keys(o).sort().join(',') !== EDGE_ASSEMBLY_ENTRY_KEYS.slice().sort().join(',')) return null;
      const txt = (v) => typeof v === 'string' && v.length > 0;
      if (!txt(o.hostFacetId) || typeof o.structureId !== 'string' || !['EAVE', 'RAKE'].includes(o.edgeType)) return null;
      if (typeof o.runLF !== 'number' || !Number.isFinite(o.runLF) || !(o.runLF > 0) || !txt(o.proposedMethod)) return null;
      if (!EDGE_METHODS.includes(o.method) || !EDGE_METALS.includes(o.metal)
          || !EDGE_METAL_OPERATIONS.includes(o.metalOperation)) return null;
      if (o.method === 'METHOD_1' ? o.stripWidthIn !== null : !EDGE_STRIP_WIDTHS_IN.includes(o.stripWidthIn)) return null;
      return { hostFacetId: o.hostFacetId, structureId: o.structureId, edgeType: o.edgeType, runLF: o.runLF,
        proposedMethod: o.proposedMethod, method: o.method, metal: o.metal, metalOperation: o.metalOperation,
        stripWidthIn: o.stripWidthIn };
    }
    function edgeAssemblyRowsFromWorkbench(entries) {
      const rows = [];
      for (const [lid, v] of Array.from(entries || []).sort((a, b) => naturalCompare(a[0], b[0]))) {
        const r = readEdgeAssemblyEntry(v);
        if (!r || typeof lid !== 'string' || !lid) continue;
        rows.push({ line_id: lid, host_face_id: r.hostFacetId, structure_id: r.structureId, edge_type: r.edgeType,
          run_LF: r.runLF, proposed_method: r.proposedMethod, method: r.method, metal: r.metal,
          metal_operation: r.metalOperation, strip_width_in: r.stripWidthIn, confirmed: true });
      }
      return rows;
    }
    // FRAME MB-01b Q2-VALLEY r1: the valley-assembly readers (inside the block the edge-assembly comparison covers, so the claim
    // codec keeps them character for character too). Only a CONFIRMED answer is held, saved or sent: per physical valley run, the
    // actual valley-cap width (no default) and the field-cap lap each side (6 in suggested; confirmed), the assembly and the
    // material's suitability, bound to the run's lines, facets, structure, length and the facets' proposed method.
    const VALLEY_ASSEMBLY_KINDS = ['SEPARATE_VALLEY_CAP', 'OVERLAPPING_FIELD_CAP'];
    const VALLEY_SUITABILITY = ['SUITABLE', 'UNSUITABLE', 'UNKNOWN'];
    const VALLEY_ASSEMBLY_ENTRY_KEYS = ['lineIds', 'hostFacetIds', 'structureId', 'runLF', 'proposedMethod', 'assembly',
      'capWidthIn', 'lapIn', 'suitability'];
    function readValleyAssemblyEntry(o) {
      if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
      if (Object.keys(o).sort().join(',') !== VALLEY_ASSEMBLY_ENTRY_KEYS.slice().sort().join(',')) return null;
      const txt = (v) => typeof v === 'string' && v.length > 0;
      const num = (v) => typeof v === 'number' && Number.isFinite(v) && v > 0;
      if (!Array.isArray(o.lineIds) || !o.lineIds.length || !o.lineIds.every(txt)
          || new Set(o.lineIds).size !== o.lineIds.length) return null;
      if (!Array.isArray(o.hostFacetIds) || o.hostFacetIds.length !== 2 || !o.hostFacetIds.every(txt)
          || o.hostFacetIds[0] === o.hostFacetIds[1]) return null;
      if (typeof o.structureId !== 'string' || !num(o.runLF) || !txt(o.proposedMethod)) return null;
      if (!VALLEY_ASSEMBLY_KINDS.includes(o.assembly) || !VALLEY_SUITABILITY.includes(o.suitability)) return null;
      if (!num(o.capWidthIn) || !num(o.lapIn)) return null;
      return { lineIds: o.lineIds.slice(), hostFacetIds: o.hostFacetIds.slice(), structureId: o.structureId, runLF: o.runLF,
        proposedMethod: o.proposedMethod, assembly: o.assembly, capWidthIn: o.capWidthIn, lapIn: o.lapIn,
        suitability: o.suitability };
    }
    function valleyAssemblyRowsFromWorkbench(entries) {
      const rows = [];
      for (const [rid, v] of Array.from(entries || []).sort((a, b) => naturalCompare(a[0], b[0]))) {
        const r = readValleyAssemblyEntry(v);
        if (!r || typeof rid !== 'string' || !rid) continue;
        rows.push({ run_id: rid, line_ids: r.lineIds, host_face_ids: r.hostFacetIds, structure_id: r.structureId,
          run_LF: r.runLF, proposed_method: r.proposedMethod, assembly: r.assembly, cap_width_in: r.capWidthIn,
          lap_in: r.lapIn, suitability: r.suitability, confirmed: true });
      }
      return rows;
    }
    // FRAME MB-01b Q5-LAYERS r1: the layer-stack readers (inside the block the edge-assembly comparison covers, so the claim codec
    // keeps them character for character too). Only a CONFIRMED answer is held, saved or sent: one assignment (a GROUP of facets
    // or one facet's OVERRIDE) with each facet's structure and confirmed area, the existing layers top to bottom (or an explicit
    // Unknown stack), each board type's status, the deck and whether the resulting support suits the new system. The shapes match
    // module2_assembly._layer_stack_rows exactly; the engine also checks the covering's own materials, the order and every hold.
    const LAYER_ASSIGNMENT_KINDS = ['GROUP', 'OVERRIDE'];
    const LAYER_KINDS = ['ASSEMBLY', 'PLY', 'COVERING', 'BOARD'];
    const LAYER_BOARD_TYPES = ['ISO', 'COVER'];
    const LAYER_STATUS_VALUES = ['KNOWN', 'UNKNOWN'];                       // each board type
    // FRAME IMPLAYER2: the list of existing layers: all known, known in part (the listed layers are facts, the rest is not known), or not known. An
    // entry saved before PARTIAL reads as before.
    const LAYER_STACK_STATUS_VALUES = ['KNOWN', 'PARTIAL', 'UNKNOWN'];
    // FRAME IMPLAYER2: areas are stored to four decimals. Entered work is never above the section's own stored figure, and there is no tolerance.
    const layerStoredArea = (v) => Math.round(Number(v) * 10000) / 10000;
    const LAYER_DECK_VALUES = ['CONTINUOUS_WOOD', 'SPACED_WOOD', 'CONCRETE', 'STEEL', 'UNKNOWN'];
    const LAYER_SUITABILITY_VALUES = ['SUITABLE', 'UNSUITABLE', 'UNKNOWN'];
    const LAYER_MEMBRANE_OPERATIONS = ['REMOVE', 'RETAIN'];
    const LAYER_BOARD_OPERATIONS = ['RETAIN', 'REMOVE_ONLY', 'R_AND_R'];
    const LAYER_STACK_ENTRY_KEYS = ['kind', 'facets', 'stackStatus', 'layers', 'boardStatus', 'deck', 'substrateSuitable'];
    // FRAME IMPLAYER1 (Owner UAT 2026-12-27): ONE optional key, `surfaceWork`: what the estimator chose for a surface marked UNSUITABLE. Absent = no
    // choice is recorded (every entry saved before this reads so; it is asked, never turned into a remedy). { choice: 'DEFER', areas: [] } = decide
    // after tear-off. Any other choice is the covering's own id with ONE entered area for every facet of the answer. The engine checks it again.
    const LAYER_SURFACE_DEFER = 'DEFER';
    function readLayerSurfaceWork(o, facets) {
      const keys = (x) => Object.keys(x).sort().join(',');
      if (!o || typeof o !== 'object' || Array.isArray(o) || keys(o) !== 'areas,choice' || !Array.isArray(o.areas)) return null;
      if (typeof o.choice !== 'string' || !o.choice || o.choice !== o.choice.trim() || o.choice.length > 40) return null;
      if (o.choice === LAYER_SURFACE_DEFER) return o.areas.length ? null : { choice: o.choice, areas: [] };
      const extent = new Map(facets.map((f) => [f.faceId, f.areaSF]));
      const areas = [];
      for (const a of o.areas) {
        if (!a || typeof a !== 'object' || Array.isArray(a) || keys(a) !== 'areaSF,faceId' || !extent.has(a.faceId)
            || areas.some((x) => x.faceId === a.faceId)) return null;
        if (typeof a.areaSF !== 'number' || !Number.isFinite(a.areaSF) || !(a.areaSF > 0) || a.areaSF !== layerStoredArea(a.areaSF)
            || a.areaSF > layerStoredArea(extent.get(a.faceId))) return null;                  // the engine checks it again, against the roof as it is now
        areas.push({ faceId: a.faceId, areaSF: a.areaSF });
      }
      return areas.length === extent.size ? { choice: o.choice, areas } : null;
    }
    // each facet also carries its application methods AS RECORDED WHEN THE STACK WAS CONFIRMED (existingMethod / proposedMethod; both
    // null = no method was recorded then) — Director DIR-Q5-B-03 / BLD-Q5-B-14: the engine holds a facet whose methods now differ
    const LAYER_STACK_FACET_KEYS = ['faceId', 'structureId', 'areaSF', 'existingMethod', 'proposedMethod'];
    const LAYER_ENTRY_KEYS = ['layerId', 'kind', 'boardType', 'material', 'thicknessIn', 'operation', 'suitable', 'likeKind'];
    function readLayerEntry(o, seen) {
      const keys = (x) => Object.keys(x).sort().join(',');
      if (!o || typeof o !== 'object' || Array.isArray(o) || keys(o) !== LAYER_ENTRY_KEYS.slice().sort().join(',')) return null;
      const txt = (v, n) => typeof v === 'string' && v.length > 0 && v === v.trim() && v.length <= n;
      if (!txt(o.layerId, 40) || seen.has(o.layerId) || !LAYER_KINDS.includes(o.kind) || !txt(o.material, 40)) return null;
      seen.add(o.layerId);
      if (o.kind === 'BOARD') {
        if (!LAYER_BOARD_TYPES.includes(o.boardType) || typeof o.thicknessIn !== 'number' || !Number.isFinite(o.thicknessIn)
            || !(o.thicknessIn > 0) || o.thicknessIn > 12 || !LAYER_BOARD_OPERATIONS.includes(o.operation)) return null;
        if (o.operation === 'RETAIN' ? typeof o.suitable !== 'boolean' : o.suitable !== null) return null;
        if (o.operation === 'R_AND_R' ? typeof o.likeKind !== 'boolean' : o.likeKind !== null) return null;
      } else if (o.boardType !== null || o.thicknessIn !== null || o.suitable !== null || o.likeKind !== null
                 || !LAYER_MEMBRANE_OPERATIONS.includes(o.operation)) {
        return null;
      }
      return { layerId: o.layerId, kind: o.kind, boardType: o.boardType, material: o.material, thicknessIn: o.thicknessIn,
        operation: o.operation, suitable: o.suitable, likeKind: o.likeKind };
    }
    function readLayerStackEntry(o) {
      const keys = (x) => Object.keys(x).sort().join(',');
      const recorded = LAYER_STACK_ENTRY_KEYS.concat(o && typeof o === 'object' && 'surfaceWork' in o ? ['surfaceWork'] : []);
      if (!o || typeof o !== 'object' || Array.isArray(o) || keys(o) !== recorded.sort().join(',')) return null;
      if (!LAYER_ASSIGNMENT_KINDS.includes(o.kind) || !Array.isArray(o.facets) || !o.facets.length) return null;
      if (o.kind === 'OVERRIDE' && o.facets.length !== 1) return null;
      const facets = [];
      const seenF = new Set();
      for (const f of o.facets) {
        if (!f || typeof f !== 'object' || Array.isArray(f) || keys(f) !== LAYER_STACK_FACET_KEYS.slice().sort().join(',')) return null;
        if (typeof f.faceId !== 'string' || !f.faceId || f.faceId !== f.faceId.trim() || f.faceId.length > 40
            || f.faceId.includes('+') || seenF.has(f.faceId) || typeof f.structureId !== 'string') return null;
        if (typeof f.areaSF !== 'number' || !Number.isFinite(f.areaSF) || !(f.areaSF > 0)) return null;
        const mtxt = (v) => typeof v === 'string' && v.length > 0 && v === v.trim() && v.length <= 40;
        if (!((f.existingMethod === null && f.proposedMethod === null)
              || (mtxt(f.existingMethod) && mtxt(f.proposedMethod) && f.proposedMethod !== 'UNKNOWN'))) return null;
        seenF.add(f.faceId);
        facets.push({ faceId: f.faceId, structureId: f.structureId, areaSF: f.areaSF, existingMethod: f.existingMethod,
          proposedMethod: f.proposedMethod });
      }
      if (!LAYER_STACK_STATUS_VALUES.includes(o.stackStatus) || !Array.isArray(o.layers)) return null;
      const seenL = new Set();
      const layers = o.layers.map((l) => readLayerEntry(l, seenL));
      if (layers.some((l) => l === null)) return null;
      if (o.stackStatus === 'UNKNOWN' ? layers.length !== 0 : o.stackStatus === 'PARTIAL' ? !layers.length : !layers.some((l) => l.kind !== 'BOARD')) return null;
      const bs = o.boardStatus;
      if (!bs || typeof bs !== 'object' || Array.isArray(bs) || keys(bs) !== LAYER_BOARD_TYPES.slice().sort().join(',')
          || !LAYER_BOARD_TYPES.every((t) => LAYER_STATUS_VALUES.includes(bs[t]))) return null;
      if (o.stackStatus !== 'PARTIAL' && layers.some((l) => l.kind === 'BOARD' && bs[l.boardType] !== 'KNOWN')) return null;      // in part: others may be there
      if (!LAYER_DECK_VALUES.includes(o.deck) || !LAYER_SUITABILITY_VALUES.includes(o.substrateSuitable)) return null;
      const out = { kind: o.kind, facets, stackStatus: o.stackStatus, layers, boardStatus: { ISO: bs.ISO, COVER: bs.COVER },
        deck: o.deck, substrateSuitable: o.substrateSuitable };
      if ('surfaceWork' in o) {
        out.surfaceWork = o.substrateSuitable === 'UNSUITABLE' ? readLayerSurfaceWork(o.surfaceWork, facets) : null;
        if (!out.surfaceWork) return null;
      }
      return out;
    }
    function layerStackRowsFromWorkbench(entries) {
      const rows = [];
      for (const [aid, v] of Array.from(entries || []).sort((a, b) => naturalCompare(a[0], b[0]))) {
        const r = readLayerStackEntry(v);
        if (!r || typeof aid !== 'string' || !aid || aid !== aid.trim() || aid.length > 64) continue;
        rows.push({ assignment_id: aid, kind: r.kind,
          facets: r.facets.map((f) => ({ face_id: f.faceId, structure_id: f.structureId, area_SF: f.areaSF,
            existing_method: f.existingMethod, proposed_method: f.proposedMethod })),
          stack_status: r.stackStatus,
          layers: r.layers.map((l) => ({ layer_id: l.layerId, kind: l.kind, board_type: l.boardType, material: l.material,
            thickness_in: l.thicknessIn, operation: l.operation, suitable: l.suitable, like_kind: l.likeKind })),
          board_status: { ISO: r.boardStatus.ISO, COVER: r.boardStatus.COVER }, deck: r.deck,
          substrate_suitable: r.substrateSuitable,
          ...(r.surfaceWork ? { surface_work: { choice: r.surfaceWork.choice,
            areas: r.surfaceWork.areas.map((a) => ({ face_id: a.faceId, area_SF: a.areaSF })) } } : {}),
          confirmed: true });
      }
      return rows;
    }
    // FRAME MB-01b OS-LOCAL r1: the localized pitch-break repair readers (inside the block the edge-assembly comparison covers, so
    // the claim codec keeps them character for character too). One entry per repair placed across a pitch break, in the break's
    // developed-surface frame (s along it, d across it: negative onto the lower facet); every number a finite foot / inch figure,
    // positive extents, both strip widths 12–18 in; the confirmation is null until the estimator confirms the layers the engine
    // derived, and then it is bound to the engine's own binding. The shapes match module2_assembly._lt_validate_rows exactly.
    // FRAME MB-01b OS-LOCAL r1 (DIR-OL-B-01): each existing layer's own confirmed removal — base sheet, cap sheet, strip.
    const LOCAL_TRANSITION_CUT_KEYS = ['baseCutS0', 'baseCutS1', 'baseCutD0', 'baseCutD1', 'capCutS0', 'capCutS1', 'capCutD0',
                                       'capCutD1', 'stripCutS0', 'stripCutS1', 'stripCutD0', 'stripCutD1'];
    const LOCAL_TRANSITION_ENTRY_KEYS = ['edgeId', 's0', 's1', 'd0', 'd1', ...LOCAL_TRANSITION_CUT_KEYS, 'stripS0',
                                         'stripS1', 'stripWidthIn', 'existingStripWidthIn', 'confirmation'];
    const LOCAL_TRANSITION_CONFIRMATION_KEYS = ['binding', 'assemblyKnown', 'stripDisturbed', 'retainedSuitable',
                                                'interfacesSufficient'];
    function readLocalTransitionEntry(o) {
      const keys = (x) => Object.keys(x).sort().join(',');
      if (!o || typeof o !== 'object' || Array.isArray(o) || keys(o) !== LOCAL_TRANSITION_ENTRY_KEYS.slice().sort().join(',')) return null;
      if (typeof o.edgeId !== 'string' || !o.edgeId || o.edgeId !== o.edgeId.trim() || o.edgeId.length > 40) return null;
      const num = (v) => typeof v === 'number' && Number.isFinite(v);
      const nums = ['s0', 's1', 'd0', 'd1', ...LOCAL_TRANSITION_CUT_KEYS, 'stripS0', 'stripS1', 'stripWidthIn',
                    'existingStripWidthIn'];
      if (!nums.every((k) => num(o[k]))) return null;
      if (!(o.s1 > o.s0 && o.d1 > o.d0 && o.stripS1 > o.stripS0)) return null;
      if (!['base', 'cap', 'strip'].every((l) => o[l + 'CutS1'] > o[l + 'CutS0'] && o[l + 'CutD1'] > o[l + 'CutD0'])) return null;
      if (!(o.stripWidthIn >= 12 && o.stripWidthIn <= 18 && o.existingStripWidthIn >= 12 && o.existingStripWidthIn <= 18)) return null;
      let c = null;
      if (o.confirmation !== null) {
        const x = o.confirmation;
        if (!x || typeof x !== 'object' || Array.isArray(x) || keys(x) !== LOCAL_TRANSITION_CONFIRMATION_KEYS.slice().sort().join(',')) return null;
        if (typeof x.binding !== 'string' || !x.binding || x.binding.length > 600) return null;
        if (![x.assemblyKnown, x.stripDisturbed, x.retainedSuitable, x.interfacesSufficient].every((v) => v === true || v === false)) return null;
        c = { binding: x.binding, assemblyKnown: x.assemblyKnown, stripDisturbed: x.stripDisturbed,
          retainedSuitable: x.retainedSuitable, interfacesSufficient: x.interfacesSufficient };
      }
      const out = { edgeId: o.edgeId };
      for (const k of nums) out[k] = o[k];
      out.confirmation = c;
      return out;
    }
    function localTransitionRowsFromWorkbench(entries) {
      const rows = [];
      for (const [rid, v] of Array.from(entries || []).sort((a, b) => naturalCompare(a[0], b[0]))) {
        const r = readLocalTransitionEntry(v);
        if (!r || typeof rid !== 'string' || !rid || rid !== rid.trim() || rid.length > 64) continue;
        rows.push({ repair_id: rid, edge_id: r.edgeId, s0: r.s0, s1: r.s1, d0: r.d0, d1: r.d1,
          base_cut_s0: r.baseCutS0, base_cut_s1: r.baseCutS1, base_cut_d0: r.baseCutD0, base_cut_d1: r.baseCutD1,
          cap_cut_s0: r.capCutS0, cap_cut_s1: r.capCutS1, cap_cut_d0: r.capCutD0, cap_cut_d1: r.capCutD1,
          strip_cut_s0: r.stripCutS0, strip_cut_s1: r.stripCutS1, strip_cut_d0: r.stripCutD0, strip_cut_d1: r.stripCutD1,
          strip_s0: r.stripS0, strip_s1: r.stripS1, strip_width_in: r.stripWidthIn,
          existing_strip_width_in: r.existingStripWidthIn,
          confirmation: r.confirmation === null ? null : { binding: r.confirmation.binding,
            assembly_known: r.confirmation.assemblyKnown, strip_disturbed: r.confirmation.stripDisturbed,
            retained_suitable: r.confirmation.retainedSuitable, interfaces_sufficient: r.confirmation.interfacesSufficient } });
      }
      return rows;
    }
    // FRAME MB-01c / Q8-A r1: the shared low-slope object readers (r1a CONTRACT §§1-3; r1b §2; Director C2). A record is held in the
    // snapshot as the camelCase twin of the engine record (lowSlopeComponents: [[objectId, entry], …]); the marker inventory is REBUILT
    // from every measured penetration, its definition and link, and every complete hand item — never taken from a list an object
    // reports about itself. These readers only read and reshape; every rule is the engine's (module2_assembly).
    const LOW_SLOPE_KINDS = ['DRAIN', 'PITCH_POCKET', 'CUSTOM_PAN', 'EXPANSION_JOINT', 'SCUPPER', 'CURB'];
    const LOW_SLOPE_FACT_KEYS = {
      DRAIN: ['assembly', 'body', 'ring', 'strainer', 'ringInclusion', 'strainerInclusion', 'flashingDisturbed',
              'hardwareOnlySuitable', 'hardwareOnlyBasis', 'reuseOnNewBody', 'reuseBasis'],
      PITCH_POCKET: ['flashingImpacted', 'fillerExclusionVerified'],
      CUSTOM_PAN: ['pieceStatus', 'operation', 'adjacentMembraneWork', 'fieldLengthIn', 'fieldWidthIn', 'junctionNote',
                   'distinctPieceConfirmed', 'pieceNote'],
      EXPANSION_JOINT: ['runKind', 'runBasisConfirmed', 'estimateRequested', 'runNote', 'distinctRunConfirmed'],
      // FRAME MB-01c / Q8-B r1: the full scupper / curb fact tables (the camelCase twins of module2_assembly._LSC_FACT_KEYS)
      SCUPPER:
        ['hostType', 'hostLineId', 'flashingDisturbed', 'existingMethod', 'proposedMethod', 'flangeContactLengthIn',
          'flangeContactWidthIn', 'operation', 'reuseSuitable', 'reuseBasis', 'hardwareOnlySuitable', 'hardwareOnlyBasis',
          'coverageConfirmed', 'coverageBasis'],
      CURB:
        ['lengthIn', 'widthIn', 'existingClearanceIn', 'netBuildupIn', 'minimumClearanceOverrideIn', 'condition', 'curbOperation',
          'raiseMethod',
          'nailerProfile', 'nailerAffectedLf', 'nailerProfileSuitable', 'nailerSuitableBasis', 'replacementClearanceIn',
          'woodRebuild', 'belowTargetAcknowledged', 'belowTargetBasis', 'flashingDisturbed', 'affectedFlashingLf', 'baseRoofLapIn',
          'capRoofLapIn', 'terminationType', 'terminationWork', 'cantExisting', 'cant', 'cantConfirmed', 'cantLf',
          'occupantKind', 'occupantNote', 'occupantOperation', 'occupantRetainedAcknowledged', 'skylightDistinctConfirmed',
          'handling', 'handlingLift', 'handlingCrane', 'handlingDisconnectReset'] };
    const LOW_SLOPE_ENTRY_KEYS = ['kind', 'hosts', 'facets', 'lineIds', 'junctionPointId', 'facts', 'confirmed', 'binding'];
    const LOW_SLOPE_CATEGORY_IDS = ['ROOF_DRAIN', 'ROOF_PITCH_POCKET', 'CUSTOM_PAN_FLASHING',
      'ROOF_SCUPPER', 'ROOF_CURB', 'ROOF_CURB_WOOD_NAILER'];   // FRAME MB-01c / Q8-B r1: + the three B shared ids
    function lowSlopeSnake(k) { return String(k).replace(/[A-Z]/g, (c) => '_' + c.toLowerCase()); }
    function lowSlopeU16(a, b) { return a < b ? -1 : (a > b ? 1 : 0); }
    function lowSlopeCategoryOnOther(type, cat) {
      return String(type || '').trim().toUpperCase() === 'OTHER'
        && LOW_SLOPE_CATEGORY_IDS.includes(String(cat || '').trim().toUpperCase());
    }
    function lowSlopeBEmpty(kind) {         // FRAME MB-01c / Q8-B r1: module2_assembly._lsc_b_empty
      const out = {};
      for (const k of LOW_SLOPE_FACT_KEYS[kind]) out[k] = k === 'occupantNote' ? '' : (k === 'skylightDistinctConfirmed' ? false : null);
      return out;
    }
    // FRAME MB-01c / Q8-B D4 (Owner 2026-12-11): the curb's required minimum — 4 in for a CONFIRMED skylight occupant, 8 in for every
    // other answer (an unanswered occupant never earns the skylight minimum); a higher per-curb minimum may be set, never a lower one.
    // module2_assembly.lsc_curb_minimum is the authority; this mirror only reads, validates and shows.
    const LOW_SLOPE_CURB_MIN_SKYLIGHT_IN = 4;
    const LOW_SLOPE_CURB_MIN_OTHER_IN = 8;
    function lowSlopeCurbDefaultMin(occupantKind) {
      return occupantKind === 'SKYLIGHT' ? LOW_SLOPE_CURB_MIN_SKYLIGHT_IN : LOW_SLOPE_CURB_MIN_OTHER_IN;
    }
    function lowSlopeCurbOverrideOk(occupantKind, v) {
      // null (the occupant default) or a finite number (never a boolean or text) at or above the occupant's default minimum
      return v === null || (typeof v === 'number' && Number.isFinite(v) && v >= lowSlopeCurbDefaultMin(occupantKind));
    }
    function lowSlopeDecExact(x) {
      // the exact decimal of a finite number's shortest text, as [BigInt mantissa, decimal scale] (decimal-safe, no binary drift)
      const m = /^(-?)(\d+)(?:\.(\d+))?(?:e([+-]?\d+))?$/.exec(String(x));
      if (!m) return null;
      const frac = m[3] || '';
      let scale = frac.length - Number(m[4] || 0);
      let mant = BigInt((m[1] || '') + m[2] + frac);
      if (scale < 0) { mant *= 10n ** BigInt(-scale); scale = 0; }
      return [mant, scale];
    }
    function lowSlopeDecCmp(a, b) {
      // sign of (a - b) for the exact decimals of two finite numbers' shortest texts
      const x = lowSlopeDecExact(a); const y = lowSlopeDecExact(b);
      if (!x || !y) return null;
      const s = Math.max(x[1], y[1]);
      const xa = x[0] * 10n ** BigInt(s - x[1]); const ya = y[0] * 10n ** BigInt(s - y[1]);
      return xa < ya ? -1 : (xa > ya ? 1 : 0);
    }
    function lowSlopeDecSubCmp(a, b, c) {
      // sign of ((a - b) - c), exactly
      const x = lowSlopeDecExact(a); const y = lowSlopeDecExact(b); const z = lowSlopeDecExact(c);
      if (!x || !y || !z) return null;
      const s = Math.max(x[1], y[1], z[1]);
      const up = (d) => d[0] * 10n ** BigInt(s - d[1]);
      const v = up(x) - up(y) - up(z);
      return v < 0n ? -1 : (v > 0n ? 1 : 0);
    }
    // FRAME MB-01c / Q8-B D6 (Owner 2026-12-11): a site-built wooden curb rebuild's measured takeoff, one nested CURB fact. Shared,
    // package-neutral lumber; the engine computes the plan and quantities (module2_assembly._lsc_rebuild_plan), this only reads.
    const LOW_SLOPE_WOOD_KEYS = ['baseStock', 'supportToFinishedIn', 'baseLf', 'finishFamily', 'finishLf', 'removedLfByProfile',
      'rrProfiles', 'suitable', 'suitableBasis'];
    const LOW_SLOPE_WOOD_PROFILES = ['1X2', '2X2', '1X4', '2X4', '2X6', '2X8', '2X10', '2X12'];
    const LOW_SLOPE_FRAME_STOCK = ['2X4', '2X6', '2X8', '2X10', '2X12'];
    const LOW_SLOPE_FINISH_FAMILIES = ['MIXED_2', 'MIXED_4'];
    function lowSlopeWoodEmpty() {
      const o = {};
      for (const k of LOW_SLOPE_WOOD_KEYS) o[k] = null;
      return o;
    }
    function lowSlopeWoodStrOk(s, max) {
      if (typeof s !== 'string') return false;
      let n = 0;
      for (let i = 0; i < s.length; i += 1) {
        const c = s.charCodeAt(i);
        if (c >= 0xD800 && c <= 0xDBFF) {
          const d = s.charCodeAt(i + 1);
          if (!(d >= 0xDC00 && d <= 0xDFFF)) return false;
          i += 1;
        } else if (c >= 0xDC00 && c <= 0xDFFF) {
          return false;
        }
        n += 1;
      }
      return n <= max;
    }
    function lowSlopeWoodOk(w) {
      // the exact roster (camelCase twin of module2_assembly._LSC_WOOD_KEYS) and every per-answer check the engine makes statically;
      // a malformed takeoff is refused, never normalized
      const num = (v) => typeof v === 'number' && Number.isFinite(v);
      const pos = (v) => v === null || (num(v) && v > 0);
      if (!w || typeof w !== 'object' || Array.isArray(w)) return false;
      if (Object.keys(w).sort().join(',') !== LOW_SLOPE_WOOD_KEYS.slice().sort().join(',')) return false;
      if (!(w.baseStock === null || LOW_SLOPE_FRAME_STOCK.includes(w.baseStock))) return false;
      if (!(w.supportToFinishedIn === null || num(w.supportToFinishedIn))) return false;
      if (!pos(w.baseLf) || !pos(w.finishLf)) return false;
      if (!(w.finishFamily === null || LOW_SLOPE_FINISH_FAMILIES.includes(w.finishFamily))) return false;
      const rm = w.removedLfByProfile;
      if (rm !== null) {
        if (!rm || typeof rm !== 'object' || Array.isArray(rm) || !Object.keys(rm).length) return false;
        for (const [k, v] of Object.entries(rm)) if (!LOW_SLOPE_WOOD_PROFILES.includes(k) || !num(v) || !(v > 0)) return false;
      }
      const rr = w.rrProfiles;
      if (rr !== null) {
        if (!Array.isArray(rr) || !rr.every((x) => LOW_SLOPE_WOOD_PROFILES.includes(x))) return false;
        if (new Set(rr).size !== rr.length) return false;
        const ord = rr.map((x) => LOW_SLOPE_WOOD_PROFILES.indexOf(x));
        if (ord.some((v, i) => i > 0 && v <= ord[i - 1])) return false;
      }
      if (!(w.suitable === null || w.suitable === true || w.suitable === false)) return false;
      if (!(w.suitableBasis === null || lowSlopeWoodStrOk(w.suitableBasis, 600))) return false;
      return (w.suitable === null) === (w.suitableBasis === null);
    }
    function lowSlopeWoodCopy(w) {
      if (w === null) return null;
      const o = {};
      for (const k of LOW_SLOPE_WOOD_KEYS) o[k] = w[k];
      if (w.removedLfByProfile !== null) o.removedLfByProfile = Object.assign({}, w.removedLfByProfile);
      if (w.rrProfiles !== null) o.rrProfiles = w.rrProfiles.slice();
      return o;
    }
    function lowSlopeWoodSnake(w) {
      // camelCase -> the engine's snake_case (the profile keys of the removal record are profiles, never renamed)
      if (w === null) return null;
      const c = lowSlopeWoodCopy(w);
      const o = {};
      for (const k of LOW_SLOPE_WOOD_KEYS) o[lowSlopeSnake(k)] = c[k];
      return o;
    }
    function lowSlopeLegacyAckPairOk(a, b) {
      // FRAME MB-01c / Q8-B R9-C1: the engine's below-target pair checks (module2_assembly._lsc_bool / _lsc_str(maxlen=120) /
      // _lsc_pair) for an answered pair: true when a is a real boolean and b a string of at most 120 code points with no lone surrogate.
      if (a !== true && a !== false) return false;
      if (typeof b !== 'string') return false;
      let n = 0;
      for (let i = 0; i < b.length; i += 1) {
        const c = b.charCodeAt(i);
        if (c >= 0xD800 && c <= 0xDBFF) {
          const d = b.charCodeAt(i + 1);
          if (!(d >= 0xDC00 && d <= 0xDFFF)) return false;
          i += 1;
        } else if (c >= 0xDC00 && c <= 0xDFFF) {
          return false;
        }
        n += 1;
      }
      return n <= 120;
    }
    function lowSlopeCurbLegacy(f) {
      // the EXACT r1c CURB fact shape (every key but minimumClearanceOverrideIn): read with the occupant default; a below-target
      // acknowledgment that no longer applies under the occupant minimum is cleared with its basis (module2_assembly._lsc_curb_legacy).
      // Measured / physical inputs are kept; a confirmed record stays changed-since-confirmation, so nothing is re-signed or billed.
      const g = Object.assign({}, f, { minimumClearanceOverrideIn: null });
      // R9-C1 (DIR-Q8B-D4-01): only a VALID pair is ever cleared (a real boolean with a string basis of at most 120 code points and no
      // lone surrogate, exactly the engine's checks). A malformed pair is left untouched, so the engine refuses it by name, as for r1c.
      if (lowSlopeLegacyAckPairOk(g.belowTargetAcknowledged, g.belowTargetBasis)) {
        const min = lowSlopeCurbDefaultMin(g.occupantKind);
        const num = (v) => typeof v === 'number' && Number.isFinite(v);
        let meets = null;
        if (g.curbOperation === 'RETAIN' && num(g.existingClearanceIn) && num(g.netBuildupIn)) {
          meets = lowSlopeDecSubCmp(g.existingClearanceIn, g.netBuildupIn, min);
        } else if (g.curbOperation === 'R_AND_R' && num(g.replacementClearanceIn)) {
          meets = lowSlopeDecCmp(g.replacementClearanceIn, min);
        }
        if (meets !== null && meets >= 0) { g.belowTargetAcknowledged = null; g.belowTargetBasis = null; }
      }
      return g;
    }
    function readLowSlopeEntry(o) {
      const keys = (x) => Object.keys(x).sort().join(',');
      const strs = (a) => Array.isArray(a) && a.every((s) => typeof s === 'string' && s.length > 0);
      if (!o || typeof o !== 'object' || Array.isArray(o) || keys(o) !== LOW_SLOPE_ENTRY_KEYS.slice().sort().join(',')) return null;
      if (!LOW_SLOPE_KINDS.includes(o.kind) || !Array.isArray(o.hosts) || !strs(o.facets) || !strs(o.lineIds)) return null;
      if (!(o.junctionPointId === null || (typeof o.junctionPointId === 'string' && o.junctionPointId.length > 0))) return null;
      if (o.confirmed !== true && o.confirmed !== false) return null;
      if (typeof o.binding !== 'string' || o.binding.length > 20000) return null;
      const hosts = [];
      for (const h of o.hosts) {
        if (!h || typeof h !== 'object' || Array.isArray(h) || keys(h) !== 'markerId,source') return null;
        if ((h.source !== 'XML' && h.source !== 'USER') || typeof h.markerId !== 'string' || !h.markerId) return null;
        hosts.push({ source: h.source, markerId: h.markerId });
      }
      let f = o.facts;
      // FRAME MB-01c / Q8-B r1 (Stage A §6.3): an A-era identity-only SCUPPER / CURB record ({} facts) reads as the full B record with
      // every answer unanswered; it is written back in the full form on save (never a confirmation, never billed).
      if ((o.kind === 'SCUPPER' || o.kind === 'CURB') && f && typeof f === 'object' && !Array.isArray(f) && Object.keys(f).length === 0) {
        f = lowSlopeBEmpty(o.kind);
      }
      if (o.kind === 'CURB' && f && typeof f === 'object' && !Array.isArray(f)              // FRAME MB-01c / Q8-B D4: the exact r1c form
          && keys(f) === LOW_SLOPE_FACT_KEYS.CURB.filter((k) => k !== 'minimumClearanceOverrideIn' && k !== 'woodRebuild').sort().join(',')) {
        f = lowSlopeCurbLegacy(f);
        f = Object.assign({}, f, { woodRebuild: null });   // D6: and no rebuild takeoff
      } else if (o.kind === 'CURB' && f && typeof f === 'object' && !Array.isArray(f)     // FRAME MB-01c / Q8-B D6: the r1d / r1e form
          && keys(f) === LOW_SLOPE_FACT_KEYS.CURB.filter((k) => k !== 'woodRebuild').sort().join(',')) {
        f = Object.assign({}, f, { woodRebuild: null });
      }
      if (!f || typeof f !== 'object' || Array.isArray(f) || keys(f) !== LOW_SLOPE_FACT_KEYS[o.kind].slice().sort().join(',')) return null;
      const facts = {};
      for (const k of LOW_SLOPE_FACT_KEYS[o.kind]) {
        const v = f[k];
        if (k === 'woodRebuild' && v !== null) {               // FRAME MB-01c / Q8-B D6: the one nested fact, checked exactly
          if (!lowSlopeWoodOk(v)) return null;
          facts[k] = lowSlopeWoodCopy(v);
          continue;
        }
        if (!(v === null || typeof v === 'string' || typeof v === 'boolean' || (typeof v === 'number' && Number.isFinite(v)))) return null;
        facts[k] = v;
      }
      // FRAME MB-01c / Q8-B D4: a per-curb minimum is null or a number at or above the occupant's default (a lower one is refused)
      if (o.kind === 'CURB' && !lowSlopeCurbOverrideOk(facts.occupantKind, facts.minimumClearanceOverrideIn)) return null;
      return { kind: o.kind, hosts, facets: o.facets.slice(), lineIds: o.lineIds.slice(), junctionPointId: o.junctionPointId,
        facts, confirmed: o.confirmed, binding: o.binding };
    }
    function lowSlopeRowsFromWorkbench(entries) {
      const rows = [];
      for (const [oid, v] of Array.from(entries || []).sort((a, b) => lowSlopeU16(String(a[0]), String(b[0])))) {
        const e = readLowSlopeEntry(v);
        if (!e || typeof oid !== 'string' || !oid) continue;
        const facts = {};
        for (const k of LOW_SLOPE_FACT_KEYS[e.kind]) facts[lowSlopeSnake(k)] = k === 'woodRebuild' ? lowSlopeWoodSnake(e.facts[k]) : e.facts[k];
        rows.push({ object_id: oid, kind: e.kind,
          hosts: e.hosts.map((h) => ({ source: h.source, marker_id: h.markerId }))
            .sort((a, b) => lowSlopeU16(a.source, b.source) || lowSlopeU16(a.marker_id, b.marker_id)),
          facets: e.facets.slice().sort(lowSlopeU16), line_ids: e.lineIds.slice().sort(lowSlopeU16),
          junction_point_id: e.junctionPointId, facts, confirmed: e.confirmed, binding: e.binding });
      }
      return rows;
    }
    function lowSlopeCanonical(v) {
      // THE canonical text the engine binds (module2_assembly.lsc_canonical): sorted ASCII keys, no whitespace, exact strings (a lone
      // surrogate is refused), ECMAScript number text, -0 as 0. null when the value cannot be bound.
      if (v === null) return 'null';
      if (v === true) return 'true';
      if (v === false) return 'false';
      if (typeof v === 'number') {
        if (!Number.isFinite(v)) return null;
        return Object.is(v, -0) ? '0' : String(v);
      }
      if (typeof v === 'string') {
        for (let i = 0; i < v.length; i += 1) {
          const c = v.charCodeAt(i);
          if (c >= 0xD800 && c <= 0xDBFF) {
            i += 1;                                   // the low half of the pair
            const d = v.charCodeAt(i);
            if (!(d >= 0xDC00 && d <= 0xDFFF)) return null;
          } else if (c >= 0xDC00 && c <= 0xDFFF) {
            return null;
          }
        }
        return JSON.stringify(v);
      }
      if (Array.isArray(v)) {
        const parts = v.map(lowSlopeCanonical);
        return parts.some((p) => p === null) ? null : '[' + parts.join(',') + ']';
      }
      if (typeof v === 'object') {
        const ks = Object.keys(v).sort(lowSlopeU16);
        if (ks.some((k) => !/^[\x00-\x7f]*$/.test(k))) return null;
        const parts = ks.map((k) => [k, lowSlopeCanonical(v[k])]);
        return parts.some((p) => p[1] === null) ? null : '{' + parts.map((p) => JSON.stringify(p[0]) + ':' + p[1]).join(',') + '}';
      }
      return null;
    }
    function lowSlopeInventoryRows(pens, defOf, groupOf, items, records) {
      // pens: [[penetrationId, hostFacetId]] — every measured penetration of this roof; defOf(id) -> its definition or null;
      // groupOf(id) -> its link group or null; items: the complete hand items; records: the engine records (for tombstones).
      const otherWords = (type, label, cat) => (String(type || '').toUpperCase() === 'OTHER'
        ? [String(label || '').trim(), String(cat || '').trim() || null] : [null, null]);
      const rows = [];
      for (const [pid, host] of pens) {
        const d = defOf(pid) || null;
        const kind = d && d.type ? String(d.type).toUpperCase() : null;
        const [ol, oc] = otherWords(kind, d && d.otherLabel, d && d.otherCategory);
        rows.push({ source: 'XML', marker_id: String(pid), host_face_id: String(host), repair_event: Boolean(d && d.repairEvent === true && d.type),
          kind_label: kind, other_label: ol, other_category: oc, group: kind ? (groupOf(String(pid)) || '') : '', user: null });
      }
      const placed = new Set();
      for (const it of items) {
        const type = String(it.type || 'OTHER').toUpperCase();
        const [ol, oc] = otherWords(type, it.otherLabel, it.otherCategory);
        const dim = it.shape === 'dimensioned' && Number(it.width) > 0 && Number(it.height) > 0;
        placed.add(String(it.designator));
        rows.push({ source: 'USER', marker_id: String(it.designator), host_face_id: String(it.hostFacetId), repair_event: it.repairEvent === true,
          kind_label: type, other_label: ol, other_category: oc, group: groupOf(String(it.designator)) || '',
          user: { shape: it.shape, x: Number(it.localPosition.x), y: Number(it.localPosition.y),
                  width: dim ? Number(it.width) : null, height: dim ? Number(it.height) : null } });
      }
      const gone = new Set();
      for (const r of records) for (const h of r.hosts) if (h.source === 'USER' && !placed.has(h.marker_id)) gone.add(h.marker_id);
      for (const m of gone) rows.push({ source: 'USER', marker_id: m, missing: true });
      return rows.sort((a, b) => lowSlopeU16(a.source, b.source) || lowSlopeU16(a.marker_id, b.marker_id));
    }
    function lowSlopeInventoryTwin(rows) {
      // the snapshot twin of the engine inventory (camelCase keys), and back again
      return rows.map((r) => ('missing' in r ? { source: r.source, markerId: r.marker_id, missing: true }
        : { source: r.source, markerId: r.marker_id, hostFaceId: r.host_face_id, repairEvent: r.repair_event, kindLabel: r.kind_label,
            otherLabel: r.other_label, otherCategory: r.other_category, group: r.group, user: r.user }));
    }
    function lowSlopeInventoryFromTwin(rows) {
      return (Array.isArray(rows) ? rows : []).map((r) => (r && 'missing' in r ? { source: r.source, marker_id: r.markerId, missing: r.missing }
        : (r ? { source: r.source, marker_id: r.markerId, host_face_id: r.hostFaceId, repair_event: r.repairEvent, kind_label: r.kindLabel,
            other_label: r.otherLabel, other_category: r.otherCategory, group: r.group, user: r.user } : r)));
    }
// ---- end of the verbatim copies

// FRAME AP-04b r2: the rain-cap rows a page-2 workbench snapshot holds, as page 2 derives them — for page 4's uncarried-
// change hold. An XML marker's host is fixed by the measurement, so it is not read here (null).
export function workbenchRainCapRows(snap) {
  const s = isObj(snap) ? snap : {};
  return rainCapRowsFromWorkbench(Object.entries(isObj(s.penetrationDefinitions) ? s.penetrationDefinitions : {}),
                                  Array.isArray(s.userAppurtenances) ? s.userAppurtenances : [], () => null);
}

// FRAME AP-04c r1: the chimney-top rows a page-2 workbench snapshot holds, as page 2 derives them (chimney links included) —
// for page 4's uncarried-change hold. An XML marker's host is fixed by the measurement, so it is not read here (null).
export function workbenchChimneyTopRows(snap) {
  const s = isObj(snap) ? snap : {};
  const groups = new Map((Array.isArray(s.appurtGroups) ? s.appurtGroups : [])
    .filter((e) => Array.isArray(e) && e.length === 2 && typeof e[0] === 'string' && typeof e[1] === 'string')
    .map((e) => [e[0], e[1]]));
  return chimneyTopRowsFromWorkbench(Object.entries(isObj(s.penetrationDefinitions) ? s.penetrationDefinitions : {}),
                                     Array.isArray(s.userAppurtenances) ? s.userAppurtenances : [], () => null,
                                     (id) => groups.get(String(id)) || null);
}
// FRAME AP-04c r1: the markers in a page-2 workbench snapshot whose chimney-top parts page 2 cannot send as they stand (an
// invalid stored choice, an XML chimney whose repair question is unanswered, a hand chimney that is not complete — page 2's
// own isUserAppComplete — or a hand chimney on an excluded facet). The derivation above skips them, so both lists could
// agree while page 2 holds parts the report does not bill: page 4 holds them by name. Read-only.
export function workbenchChimneyTopAwaiting(snap) {
  const s = isObj(snap) ? snap : {};
  const out = [];
  const excluded = new Set((Array.isArray(s.excludedFacets) ? s.excludedFacets : []).map(String));
  const defs = isObj(s.penetrationDefinitions) ? s.penetrationDefinitions : {};
  for (const id of Object.keys(defs).sort(naturalCompare)) {
    const d = defs[id];
    if (!isObj(d) || d.chimneyTop === undefined) continue;
    if (readChimneyTop(d.type, d.chimneyTop) === false || (d.repairEvent !== true && d.repairEvent !== false)) out.push(String(id));
  }
  for (const it of (Array.isArray(s.userAppurtenances) ? s.userAppurtenances : [])) {
    if (!isObj(it) || it.chimneyTop === undefined) continue;
    const name = typeof it.designator === 'string' ? it.designator.trim() : '';
    if (!name) continue;
    if (readChimneyTop(it.type, it.chimneyTop) === false || !isUserAppComplete(it) || excluded.has(String(it.hostFacetId))) out.push(name);
  }
  return out;
}

const isId = (v) => typeof v === 'string' && v.length > 0;
const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
const isStr = (v) => typeof v === 'string';
const isPoint = (v) => Array.isArray(v) && v.length === 2 && isNum(v[0]) && isNum(v[1]);

function snapInvalid(what) { fail('This claim file is not valid — its page-2 workbench snapshot ' + what + '.'); }
function snapDiffers(what) {
  fail('This claim file is inconsistent — its page-2 workbench snapshot does not match the confirmed selection ('
    + what + '), so going back to page 2 would show — and recompute — a different claim.');
}

function snapPairs(snap, key, readValue) {   // [[id, value], …] — the shape page 2 writes for every Map it keeps
  if (!(key in snap)) return new Map();
  const v = snap[key];
  if (!Array.isArray(v)) snapInvalid(key + ' is not a list of [id, value] pairs');
  const out = new Map();
  for (const p of v) {
    if (!Array.isArray(p) || p.length !== 2 || !isId(p[0])) snapInvalid(key + ' is not a list of [id, value] pairs');
    if (out.has(p[0])) snapInvalid(key + ' names ' + p[0] + ' twice');
    const val = readValue(p[1]);
    if (val === null) snapInvalid(key + ' holds an unreadable value for ' + p[0]);
    out.set(p[0], val);
  }
  return out;
}

function snapIds(snap, key) {
  if (!(key in snap)) return [];
  const v = snap[key];
  if (!Array.isArray(v) || !v.every(isId)) snapInvalid(key + ' is not a list of ids');
  if (new Set(v).size !== v.length) snapInvalid(key + ' names an id twice');
  return v;
}

// -> the snapshot as page 2 holds it after restorePage2FromSnapshot, or a refusal. Every field page 2 reads is checked
// for the shape page 2 reads it in; an absent field reads as empty, exactly as page 2 reads it.
function readSnapshot(snap, xmlText) {
  const extra = Object.keys(snap).filter((k) => !SNAPSHOT_KEYS.includes(k));
  if (extra.length) snapInvalid('carries unexpected fields (' + extra.join(', ') + ')');
  if (snap.xmlText !== xmlText) {
    fail('This claim file is inconsistent — its page-2 snapshot was made on a different measurement of the roof.');
  }
  if ((snap.predominantSystem != null) || (Array.isArray(snap.facetSystems) && snap.facetSystems.length)
      || ('facetSystems' in snap && !Array.isArray(snap.facetSystems)) || snap.shakeMeasurements != null) {
    fail('This claim file is not valid — its page-2 snapshot carries a second material authority.');
  }
  if ('computeMode' in snap && snap.computeMode !== 'live' && snap.computeMode !== 'manual') snapInvalid('has an unknown compute mode');
  if ('nextUserAppNumber' in snap && !(Number.isInteger(snap.nextUserAppNumber) && snap.nextUserAppNumber >= 1)) {
    snapInvalid('has an unreadable next user-item number');
  }
  if ('noHighSlope' in snap && typeof snap.noHighSlope !== 'boolean') snapInvalid('has an unreadable high-slope answer');
  if ('savedAt' in snap && !isStr(snap.savedAt)) snapInvalid('has an unreadable time stamp');

  const valleys = snapPairs(snap, 'selectedValleys', (faces) =>
    (Array.isArray(faces) && faces.every(isId) && new Set(faces).size === faces.length) ? new Set(faces) : null);
  const transitions = snapPairs(snap, 'transitionRepairs', (f) => (isObj(f) ? readTransitionFact(f) : null));
  // FRAME MB-01b R3a r1: the pitch-break width answers — an unreadable one (not a finite 12–18 in width with a true-boolean
  // confirmation and its binding) REFUSES the file; it is never dropped, clamped or defaulted.
  const widths = snapPairs(snap, 'transitionWidths', (w) => readTransitionWidth(w));
  // FRAME MB-01b R3a-OS r1: the one-sided splice answers — an unreadable one (no binding, a non-boolean suitability, an unknown
  // rake drip-edge answer, an unknown key, or no answer at all) REFUSES the file; it is never dropped or defaulted.
  const splices = snapPairs(snap, 'transitionSplices', (sp) => readTransitionSplice(sp));
  // FRAME MB-01b R3c r1: the mixed-transition answers — an unreadable one (no binding, a non-boolean answer, a metal width other
  // than 14 / 20, a strip width outside 12–18, an unknown key, or no answer at all) REFUSES the file; never dropped or defaulted.
  const mixed = snapPairs(snap, 'transitionMixed', (mx) => readTransitionMixed(mx));
  const groups = snapPairs(snap, 'appurtGroups', (g) => (isId(g) ? g : null));
  const sizes = snapPairs(snap, 'appurtSizes', (s) => (isId(s) ? s : null));
  const ridges = snapPairs(snap, 'ridgeVents', (r) => (isObj(r) && Object.keys(r).length === 2 && isId(r.vent_type)
    && isNum(r.vented_LF) && r.vented_LF > 0) ? { vent_type: r.vent_type, vented_LF: r.vented_LF } : null);
  const high = snapIds(snap, 'highSlopeFacets');
  const replaced = snapIds(snap, 'replacedFacets');
  const excluded = snapIds(snap, 'excludedFacets');
  if (snap.noHighSlope === true && high.length) snapInvalid('both dismisses high-slope charges and marks facets as 2-story');

  const defs = new Map();
  if ('penetrationDefinitions' in snap) {
    if (!isObj(snap.penetrationDefinitions)) snapInvalid('penetrationDefinitions is not a record');
    for (const [id, d] of Object.entries(snap.penetrationDefinitions)) {
      const ok = isObj(d) && Object.keys(d).every((k) => PENETRATION_DEFINITION_KEYS.includes(k))
        && (!('type' in d) || isStr(d.type)) && (!('otherLabel' in d) || isStr(d.otherLabel))
        && (!('otherCategory' in d) || isStr(d.otherCategory)) && (!('operation' in d) || isStr(d.operation))
        && (!('repairEvent' in d) || d.repairEvent === true || d.repairEvent === false || d.repairEvent === null);
      if (!ok || !id) snapInvalid('holds an unreadable definition for penetration ' + id);
      // FRAME AP-04b r2: a rain cap is a size this jack type takes, with a true / false collar — both, or neither
      if (readRainCapChoice(d.type, d.rainCap, d.collar) === false) snapInvalid('holds an invalid rain cap for penetration ' + id);
      // FRAME AP-04c r1: chimney-top parts only on a chimney, as a valid roster; an Other item never takes a top category
      if (readChimneyTop(d.type, d.chimneyTop) === false) snapInvalid('holds an invalid chimney-top choice for penetration ' + id);
      if (isChimneyTopOther(d.type, d.otherCategory)) snapInvalid('gives Other penetration ' + id + ' a chimney-top category');
      if (lowSlopeCategoryOnOther(d.type, d.otherCategory)) snapInvalid('gives Other penetration ' + id + ' a shared low-slope category');   // FRAME MB-01c / Q8-A r1
      const view = { type: d.type || '', repairEvent: d.repairEvent === undefined ? null : d.repairEvent,
                     otherLabel: d.otherLabel || '', otherCategory: d.otherCategory || '', operation: d.operation || '' };
      if ('rainCap' in d) { view.rainCap = d.rainCap; view.collar = d.collar; }
      if ('chimneyTop' in d) view.chimneyTop = d.chimneyTop;
      defs.set(id, view);
    }
  }

  const items = [];
  if ('userAppurtenances' in snap) {
    if (!Array.isArray(snap.userAppurtenances)) snapInvalid('userAppurtenances is not a list');
    const seen = new Set();
    for (const it of snap.userAppurtenances) {
      const ok = isObj(it) && Object.keys(it).every((k) => USER_APP_KEYS.includes(k))
        && USER_APP_REQUIRED.every((k) => k in it)
        && isStr(it.designator) && /^U[0-9]+$/.test(it.designator) && isId(it.hostFacetId) && isStr(it.type)
        && (it.repairEvent === true || it.repairEvent === false || it.repairEvent === null)
        && (it.shape === 'dimensioned' || it.shape === 'point') && isPoint(it.sharedPoint)
        && typeof it.confirmed === 'boolean'
        && (it.width == null || isNum(it.width)) && (it.height == null || isNum(it.height))
        && (it.localPosition == null || (isObj(it.localPosition) && isNum(it.localPosition.x) && isNum(it.localPosition.y)))
        && (it.lastCarvedSF == null || isNum(it.lastCarvedSF))
        && (!('otherLabel' in it) || isStr(it.otherLabel)) && (!('otherCategory' in it) || isStr(it.otherCategory))
        && (!it.confirmed || isObj(it.localPosition));          // a placed item has engine coordinates
      if (!ok) snapInvalid('holds an unreadable user-defined item');
      if (readRainCapChoice(it.type, it.rainCap, it.collar) === false) {          // FRAME AP-04b r2
        snapInvalid('holds an invalid rain cap for user-defined item ' + it.designator);
      }
      if (readChimneyTop(it.type, it.chimneyTop) === false) {                    // FRAME AP-04c r1
        snapInvalid('holds an invalid chimney-top choice for user-defined item ' + it.designator);
      }
      if (isChimneyTopOther(it.type, it.otherCategory)) snapInvalid('gives Other item ' + it.designator + ' a chimney-top category');
      if (lowSlopeCategoryOnOther(it.type, it.otherCategory)) snapInvalid('gives Other item ' + it.designator + ' a shared low-slope category');   // FRAME MB-01c / Q8-A r1
      if (seen.has(it.designator)) snapInvalid('names user-defined item ' + it.designator + ' twice');
      seen.add(it.designator);
      items.push(it);
    }
  }

  let reviews = [];
  if ('reviewConfirmations' in snap) {
    const r = snap.reviewConfirmations;
    if (!Array.isArray(r) || !r.every((k) => isStr(k) && /^[0-9a-f]{32}$/i.test(k))) snapInvalid('holds an unreadable review answer');
    reviews = r.map((k) => k.toLowerCase());
  }
  let eave = null;
  if ('eaveIws' in snap && snap.eaveIws !== null) {
    const e = snap.eaveIws;
    if (!isObj(e) || Object.keys(e).length !== 2 || typeof e.code !== 'boolean' || typeof e.existing !== 'boolean'
        || !(e.code || e.existing)) snapInvalid('holds an unreadable eave ice & water answer');
    eave = { code: e.code, existing: e.existing };
  }
  // FRAME MB-01b R4a r1: the combined repair patches page 2 holds — [[id, {hostFacetId, members, x, y, width, height,
  // confirmed, memberSigs}]]; read exactly, never repaired
  const clusters = new Map();
  if ('patchClusters' in snap) {
    if (!Array.isArray(snap.patchClusters)) snapInvalid('patchClusters is not a list');
    for (const e of snap.patchClusters) {
      const c = Array.isArray(e) && e.length === 2 ? e[1] : null;
      const ok = c && isStr(e[0]) && e[0].length > 0 && isObj(c)
        && canonical(Object.keys(c).sort()) === canonical(PATCH_CLUSTER_SNAPSHOT_KEYS.slice().sort())
        && isId(c.hostFacetId) && Array.isArray(c.members) && c.members.length >= 2 && c.members.every(isPatchMember)
        && isFiniteNum(c.x) && isFiniteNum(c.y) && isFiniteNum(c.width) && isFiniteNum(c.height) && c.width > 0 && c.height > 0
        && typeof c.confirmed === 'boolean' && isObj(c.memberSigs)
        && Object.values(c.memberSigs).every((v) => v === null || isStr(v));
      if (!ok) snapInvalid('holds an unreadable combined repair patch');
      if (clusters.has(e[0])) snapInvalid('names combined repair patch ' + e[0] + ' twice');
      clusters.set(e[0], c);
    }
  }
  // FRAME MB-01b R4b r1: the field repairs and decisions page 2 holds — WHOLE (unconfirmed and negative answers too); read
  // exactly, never repaired
  const fieldRepairs = new Map();
  if ('fieldRepairs' in snap) {
    if (!Array.isArray(snap.fieldRepairs)) snapInvalid('fieldRepairs is not a list');
    for (const e of snap.fieldRepairs) {
      const r = Array.isArray(e) && e.length === 2 ? e[1] : null;
      const num = (v) => v === null || isFiniteNum(v);
      const ok = r && isStr(e[0]) && e[0].length > 0 && sameKeys(r, FIELD_REPAIR_SNAPSHOT_KEYS) && isId(r.hostFacetId)
        && (r.repairType === '' || FIELD_REPAIR_TYPES.includes(r.repairType)) && isFiniteNum(r.x) && isFiniteNum(r.y)
        && num(r.width) && num(r.height) && (r.suitability === true || r.suitability === false || r.suitability === null)
        && (r.sharedPoint === null || (Array.isArray(r.sharedPoint) && r.sharedPoint.length === 2 && r.sharedPoint.every(isFiniteNum)))
        && typeof r.confirmed === 'boolean';
      if (!ok) snapInvalid('holds an unreadable field repair');
      if (fieldRepairs.has(e[0])) snapInvalid('names field repair ' + e[0] + ' twice');
      fieldRepairs.set(e[0], r);
    }
  }
  const fieldRepairGroups = new Map();
  if ('fieldRepairGroups' in snap) {
    if (!Array.isArray(snap.fieldRepairGroups)) snapInvalid('fieldRepairGroups is not a list');
    for (const e of snap.fieldRepairGroups) {
      const g = Array.isArray(e) && e.length === 2 ? e[1] : null;
      const num = (v) => v === null || isFiniteNum(v);
      const ok = g && isStr(e[0]) && e[0].length > 0 && sameKeys(g, FIELD_REPAIR_GROUP_SNAPSHOT_KEYS) && isId(g.hostFacetId)
        && Array.isArray(g.members) && g.members.length >= 2 && g.members.every((m) => isStr(m) && m.length > 0)
        && FIELD_REPAIR_DECISIONS.includes(g.decision) && num(g.x) && num(g.y) && num(g.width) && num(g.height)
        && typeof g.confirmed === 'boolean' && isObj(g.memberSigs) && Object.values(g.memberSigs).every((v) => v === null || isStr(v));
      if (!ok) snapInvalid('holds an unreadable field-repair decision');
      if (fieldRepairGroups.has(e[0]) || fieldRepairs.has(e[0])) snapInvalid('names field-repair decision ' + e[0] + ' twice');
      fieldRepairGroups.set(e[0], g);
    }
  }
  // FRAME MB-01b R5a r1: the wall-run answers page 2 holds — WHOLE (partial answers too); read exactly, never repaired
  const wallRuns = new Map();
  if ('wallRuns' in snap) {
    if (!Array.isArray(snap.wallRuns)) snapInvalid('wallRuns is not a list');
    for (const e of snap.wallRuns) {
      const r = Array.isArray(e) && e.length === 2 ? e[1] : null;
      const ok = r && isStr(e[0]) && e[0].length > 0 && (sameKeys(r, WALL_RUN_SNAPSHOT_KEYS)
        || (hasParapet(r) && sameKeys(r, WALL_RUN_SNAPSHOT_KEYS.concat(['parapet']))))   // FRAME MB-01b R5b r1
        && readWallRunEntry(r) !== null && (!hasParapet(r) || canonical(readWallRunEntry(r).parapet) === canonical(r.parapet));
      if (!ok) snapInvalid('holds an unreadable wall-run answer');
      if (wallRuns.has(e[0])) snapInvalid('names wall run ' + e[0] + ' twice');
      wallRuns.set(e[0], r);
    }
  }
  // FRAME MB-01b Q4-EDGE r1: the confirmed application methods and edge-assembly answers — read exactly, never repaired
  const appMethods = new Map();
  if ('applicationMethods' in snap) {
    if (!Array.isArray(snap.applicationMethods)) snapInvalid('applicationMethods is not a list');
    for (const e of snap.applicationMethods) {
      const ok = Array.isArray(e) && e.length === 2 && isStr(e[0]) && e[0].length > 0 && !e[0].includes('+')
        && readApplicationMethodEntry(e[1]) !== null;
      if (!ok) snapInvalid('holds an unreadable application-method answer');
      if (appMethods.has(e[0])) snapInvalid('names the application method of facet ' + e[0] + ' twice');
      appMethods.set(e[0], e[1]);
    }
  }
  const edgeAssemblies = new Map();
  if ('edgeAssemblies' in snap) {
    if (!Array.isArray(snap.edgeAssemblies)) snapInvalid('edgeAssemblies is not a list');
    for (const e of snap.edgeAssemblies) {
      const ok = Array.isArray(e) && e.length === 2 && isStr(e[0]) && e[0].length > 0 && readEdgeAssemblyEntry(e[1]) !== null;
      if (!ok) snapInvalid('holds an unreadable edge-assembly answer');
      if (edgeAssemblies.has(e[0])) snapInvalid('names edge run ' + e[0] + ' twice');
      edgeAssemblies.set(e[0], e[1]);
    }
  }
  // FRAME MB-01b Q2-VALLEY r1: the confirmed valley-assembly answers — read exactly, never repaired
  const valleyAssemblies = new Map();
  if ('valleyAssemblies' in snap) {
    if (!Array.isArray(snap.valleyAssemblies)) snapInvalid('valleyAssemblies is not a list');
    const seenLines = new Set();
    for (const e of snap.valleyAssemblies) {
      const ok = Array.isArray(e) && e.length === 2 && isStr(e[0]) && e[0].length > 0 && readValleyAssemblyEntry(e[1]) !== null;
      if (!ok) snapInvalid('holds an unreadable valley-assembly answer');
      if (valleyAssemblies.has(e[0])) snapInvalid('names valley run ' + e[0] + ' twice');
      for (const l of e[1].lineIds) {
        if (seenLines.has(l)) snapInvalid('names valley line ' + l + ' in two runs');
        seenLines.add(l);
      }
      valleyAssemblies.set(e[0], e[1]);
    }
  }
  const layerStacks = new Map();                                       // FRAME MB-01b Q5-LAYERS r1
  if ('layerStacks' in snap) {
    if (!Array.isArray(snap.layerStacks)) snapInvalid('layerStacks is not a list');
    const inGroup = new Set();
    const inOverride = new Set();
    for (const e of snap.layerStacks) {
      const ok = Array.isArray(e) && e.length === 2 && isStr(e[0]) && e[0].length > 0 && e[0] === e[0].trim() && e[0].length <= 64
        && readLayerStackEntry(e[1]) !== null;
      if (!ok) snapInvalid('holds an unreadable layer-stack answer');
      if (layerStacks.has(e[0])) snapInvalid('names layer-stack answer ' + e[0] + ' twice');
      const book = e[1].kind === 'GROUP' ? inGroup : inOverride;
      for (const f of e[1].facets) {
        if (book.has(f.faceId)) snapInvalid('puts facet ' + f.faceId + ' in two layer-stack ' + (e[1].kind === 'GROUP' ? 'groups' : 'overrides'));
        book.add(f.faceId);
      }
      layerStacks.set(e[0], e[1]);
    }
  }
  const localTransitionRepairs = new Map();                            // FRAME MB-01b OS-LOCAL r1
  if ('localTransitionRepairs' in snap) {
    if (!Array.isArray(snap.localTransitionRepairs)) snapInvalid('localTransitionRepairs is not a list');
    for (const e of snap.localTransitionRepairs) {
      const ok = Array.isArray(e) && e.length === 2 && isStr(e[0]) && e[0].length > 0 && e[0] === e[0].trim() && e[0].length <= 64
        && readLocalTransitionEntry(e[1]) !== null;
      if (!ok) snapInvalid('holds an unreadable localized pitch-break repair');
      if (localTransitionRepairs.has(e[0]) || fieldRepairs.has(e[0])) snapInvalid('names localized pitch-break repair ' + e[0] + ' twice');
      localTransitionRepairs.set(e[0], readLocalTransitionEntry(e[1]));
    }
  }
  // FRAME MB-01c / Q8-A r1: the shared low-slope objects (page 2's own reader; an unreadable one REFUSES the file, never dropped) and the
  // marker inventory twin as saved (compared below with the selection's and with the one this roof rebuilds).
  const lowSlope = new Map();
  if (('lowSlopeComponents' in snap) !== ('lowSlopeMarkerInventory' in snap)) snapInvalid('holds shared low-slope objects without their marker inventory');
  if ('lowSlopeComponents' in snap) {
    if (!Array.isArray(snap.lowSlopeComponents) || !snap.lowSlopeComponents.length) snapInvalid('lowSlopeComponents is not a non-empty list');
    for (const e of snap.lowSlopeComponents) {
      const v = Array.isArray(e) && e.length === 2 && isStr(e[0]) && e[0].length > 0 ? readLowSlopeEntry(e[1]) : null;
      if (!v) snapInvalid('holds an unreadable shared low-slope object');
      if (lowSlope.has(e[0])) snapInvalid('names shared low-slope object ' + e[0] + ' twice');
      lowSlope.set(e[0], v);
    }
    if (!Array.isArray(snap.lowSlopeMarkerInventory) || !snap.lowSlopeMarkerInventory.every(isObj)) {
      snapInvalid('lowSlopeMarkerInventory is not a list of records');
    }
  }
  const lowSlopeInventory = 'lowSlopeMarkerInventory' in snap ? lowSlopeInventoryFromTwin(snap.lowSlopeMarkerInventory) : [];
  return { valleys, transitions, groups, sizes, ridges, high, replaced, excluded, defs, items, reviews, eave, clusters,
           lowSlope, lowSlopeInventory,                                   // FRAME MB-01c / Q8-A r1
           fieldRepairs, fieldRepairGroups, wallRuns, widths, splices,   // FRAME MB-01b R3a r1: widths; R3a-OS r1: splices
           mixed,                                                         // FRAME MB-01b R3c r1
           appMethods, edgeAssemblies,                                    // FRAME MB-01b Q4-EDGE r1
           valleyAssemblies,                                              // FRAME MB-01b Q2-VALLEY r1
           layerStacks,                                                   // FRAME MB-01b Q5-LAYERS r1
           localTransitionRepairs };                                      // FRAME MB-01b OS-LOCAL r1
}

function sortedCanon(rows) { return (rows || []).map(canonical).sort(); }
function sameRows(a, b) {
  const x = sortedCanon(a), y = sortedCanon(b);
  return x.length === y.length && x.every((v, i) => v === y[i]);
}
function withoutKeys(row, keys) {
  const o = Object.assign({}, row);
  for (const k of keys) delete o[k];
  return o;
}
// The user row userAppRowsForEngine() emits for a complete item, minus what only the geometry decides (size_class).
function userRowFor(it, view) {
  const row = {
    designator: it.designator, host_facet_id: it.hostFacetId,
    position: { x: Number(it.localPosition.x), y: Number(it.localPosition.y) },
    shape: it.shape, kind_label: String(it.type || 'OTHER').toUpperCase(), repair_event: it.repairEvent === true,
    group: view.groups.get(String(it.designator)) || String(it.designator)
  };
  if (it.shape === 'dimensioned' && Number(it.width) > 0 && Number(it.height) > 0) {   // AP-04c r1: as page 2 sends it
    row.width = Number(it.width); row.height = Number(it.height);
  }
  if (String(it.type || '').toUpperCase() === 'OTHER') {
    row.other_label = String(it.otherLabel || '').trim();
    row.other_category = String(it.otherCategory || '').trim() || null;
  }
  return row;
}

// Geometry-free relations between the snapshot and the ONE confirmed selection. Each says: page 2, restored from this
// snapshot, holds exactly the confirmed choices — no fewer (a lost selection) and no more (an invented one).
function snapshotMatchesSelection(view, sel) {
  // valley picks: each pick (valley, facet) is a confirmed intersection, or lies on a confirmed notch; every confirmed
  // intersection is picked; every notch valley is picked on at least one of the notch's facets.
  const picks = [];
  for (const [v, faces] of view.valleys) for (const f of faces) picks.push([v, f]);
  const inter = new Set(sel.valley_intersections.map((r) => String(r.valley_id) + '\u0000' + String(r.face_id)));
  const notches = sel.notches.map((n) => ({ valleys: (n.valley_ids || []).map(String), members: (n.member_face_ids || []).map(String) }));
  for (const [v, f] of picks) {
    if (!inter.has(v + '\u0000' + f) && !notches.some((n) => n.valleys.includes(v) && n.members.includes(f))) {
      snapDiffers('valley ' + v + ' is picked on facet ' + f + ', which the confirmed selection does not repair');
    }
  }
  const pickSet = new Set(picks.map(([v, f]) => v + '\u0000' + f));
  for (const key of inter) if (!pickSet.has(key)) snapDiffers('a confirmed valley repair is not picked: valley ' + key.replace('\u0000', ' on facet '));
  for (const n of notches) {
    for (const v of n.valleys) {
      if (!n.members.some((f) => pickSet.has(v + '\u0000' + f))) snapDiffers('confirmed notch valley ' + v + ' is not picked');
    }
  }
  // every recorded transition answer (damage claim or not) — transitionRepairRows() sends them all
  // FRAME MB-01b R3a r1: rebuilt by page 2's own builder (transitionRowsFromWorkbench), so a width answer must be in the
  // confirmed selection exactly as the snapshot holds it — a width lost, added or changed differs; no width = R5b r1a's rows
  const trRows = transitionRowsFromWorkbench(view.transitions.entries(), (view.widths || new Map()).entries(),
                                             (view.splices || new Map()).entries(),   // FRAME MB-01b R3a-OS r1
                                             (view.mixed || new Map()).entries());    // FRAME MB-01b R3c r1
  if (!sameRows(trRows, sel.transition_repairs)) snapDiffers('different transition answers');
  const ridgeRows = Array.from(view.ridges.entries()).map(([edge_id, r]) => ({ edge_id, vent_type: r.vent_type, vented_LF: r.vented_LF }));
  if (!sameRows(ridgeRows, sel.ridge_vents)) snapDiffers('different ridge vents');
  if (!sameRows(view.high.map((id) => ({ face_id: id, high: true })), sel.high_slope_facets)) snapDiffers('different 2-story facets');
  if (!sameStringSet(view.replaced, sel.replaced_facets.map((r) => r && r.face_id))) snapDiffers('different replaced slopes');
  if (!sameStringSet(view.excluded, sel.excluded_facets || [])) {
    fail('This claim file is inconsistent — its page-2 snapshot and the confirmed selection exclude different facets.');
  }
  if (!sameStringSet(view.reviews, (sel.appurtenance_reviews || []).map((r) => r && String(r.key || '').toLowerCase()))
      || (sel.appurtenance_reviews || []).some((r) => !isObj(r) || r.decision !== 'CONFIRMED')) {
    snapDiffers('different appurtenance review answers');
  }
  if (canonical(view.eave) !== canonical(sel.eave_iws)) snapDiffers('a different eave ice & water answer');
  // XML penetrations: a repair-event definition for exactly the confirmed rows, with the same answers
  const repairDefs = Array.from(view.defs.entries()).filter(([, d]) => d.repairEvent === true && d.type).map(([id]) => id);
  if (!sameStringSet(repairDefs, sel.appurtenances.map((r) => r && r.penetration_face_id))) {
    snapDiffers('different penetrations marked as repair events');
  }
  for (const r of sel.appurtenances) {
    const d = view.defs.get(String(r.penetration_face_id));
    const want = { kind_label: String(d.type).toUpperCase(), group: view.groups.get(String(r.penetration_face_id)) || String(r.penetration_face_id), contacted: true };
    if (want.kind_label === 'OTHER') { want.other_label = String(d.otherLabel || '').trim(); want.other_category = String(d.otherCategory || '').trim() || null; }
    if (isPowerVentType(d.type)) want.operation = String(d.operation || '').toUpperCase();
    const got = {};
    for (const k of Object.keys(want)) got[k] = r[k];
    if (canonical(got) !== canonical(want)) snapDiffers('penetration ' + r.penetration_face_id + ' is described differently');
  }
  // user-defined items: the complete ones are exactly the confirmed user rows, field for field
  const complete = view.items.filter(isUserAppComplete);
  if (!sameStringSet(complete.map((it) => it.designator), sel.user_appurtenance_repairs.map((r) => r && r.designator))) {
    snapDiffers('different user-defined repair items');
  }
  for (const it of complete) {
    const r = sel.user_appurtenance_repairs.find((x) => x.designator === it.designator);
    if (canonical(userRowFor(it, view)) !== canonical(withoutKeys(r, ['size_class']))) {
      snapDiffers('user-defined item ' + it.designator + ' is described differently');
    }
  }
  // FRAME AP-03 r1a (QA-AP03-r1-H1 / H2): the chimney SIZE CLASS — it picks the flashing product (S 24x24 RFG FLCH<,
  // A 32x36 RFG FLCH, L 60x24 RFG FLCH>). Page 2 sends, for every confirmed chimney row (XML and hand), its explicit choice
  // for the PHYSICAL chimney — keyed on the group's membership, the sorted member ids joined by '+' (groupSignature) — or,
  // with no choice, a suggestion from the roof's footprint. The explicit choice is a snapshot fact, so it is compared here
  // geometry-free: a choice that is not the confirmed size class is a difference, named. With NO explicit choice nothing
  // is compared here (page 2's suggestion needs the roof's layout; the layout-aware rebuild on Load, verifyClaimLayout,
  // compares it); a link or unlink changes the signature, and the group itself is compared above.
  const sizeSignature = (id) => {
    const gid = view.groups.get(String(id)) || null;
    if (!gid) return String(id);
    const members = [];
    for (const [m, g] of view.groups.entries()) if (g === gid) members.push(m);
    return (members.length ? members : [String(id)]).sort(naturalCompare).join('+');
  };
  const SIZE_NAME = { S: 'Small', A: 'Average', L: 'Large' };
  const confirmedChimneys = []
    .concat(sel.appurtenances.filter((r) => isObj(r) && String(r.kind_label || '').toUpperCase() === 'CHIMNEY')
      .map((r) => [String(r.penetration_face_id), r]))
    .concat(sel.user_appurtenance_repairs.filter((r) => isObj(r) && String(r.kind_label || '').toUpperCase() === 'CHIMNEY')
      .map((r) => [String(r.designator), r]));
  for (const [id, r] of confirmedChimneys) {
    const sig = sizeSignature(id);
    if (!view.sizes.has(sig)) continue;
    const chosen = view.sizes.get(sig);
    const where = 'chimney ' + id + (sig.includes('+') ? ' (linked ' + sig + ')' : '');
    if (!Object.prototype.hasOwnProperty.call(SIZE_NAME, chosen)) snapDiffers(where + ' has an unreadable size choice');
    if (r.size_class !== chosen) {
      snapDiffers(where + ' is ' + SIZE_NAME[chosen] + ' on page 2 but '
        + (SIZE_NAME[r.size_class] || 'an unreadable size') + ' in the confirmed scope');
    }
  }
  // FRAME AP-04b r2: the rain caps — exactly the markers' own choices, no more and no fewer. An XML marker's host is
  // checked on the roof (verifyClaimLayout); every other field here.
  const noXmlHost = (rows) => (rows || []).map((r) => (isObj(r) && r.source === 'XML' ? withoutKeys(r, ['host_face_id']) : r));
  if (!sameRows(noXmlHost(rainCapRowsFromWorkbench(view.defs.entries(), view.items, () => null)),
                noXmlHost(sel.appurtenance_components || []))) {
    snapDiffers('different rain caps');
  }
  // FRAME AP-04c r1: the chimney-top parts — exactly the markers' own choices and chimney links, no more and no fewer
  const groupOf = (id) => view.groups.get(String(id)) || null;
  if (!sameRows(noXmlHost(chimneyTopRowsFromWorkbench(view.defs.entries(), view.items, () => null, groupOf)),
                noXmlHost(sel.chimney_top_components || []))) {
    snapDiffers('different chimney-top parts');
  }
  // FRAME MB-01b R4a r1: the combined repair patches — exactly the confirmed, unchanged rectangles, no more and no fewer
  if (!sameRows(patchClusterRowsFromWorkbench(view.clusters.entries(), view.defs.entries(), view.items),
                sel.repair_patch_clusters || [])) {
    snapDiffers('different combined repair patches');
  }
  // FRAME MB-01b R4b r1: the field repairs and decisions — exactly the confirmed rows page 2 derives, no more and no fewer
  if (!sameRows(fieldRepairRowsFromWorkbench(view.fieldRepairs.entries()), sel.field_repairs || [])) {
    snapDiffers('different field repairs');
  }
  if (!sameRows(fieldRepairGroupRowsFromWorkbench(view.fieldRepairGroups.entries(), view.fieldRepairs.entries()),
                sel.field_repair_groups || [])) {
    snapDiffers('different field-repair decisions');
  }
  // FRAME MB-01b R5a r1: the wall-run answers — exactly the rows page 2 derives, no more and no fewer
  if (!sameRows(wallRunRowsFromWorkbench(view.wallRuns.entries()), sel.wall_runs || [])) {
    snapDiffers('different wall-run answers');
  }
  // FRAME MB-01b Q4-EDGE r1: the application methods and edge-assembly answers — exactly the rows page 2 derives
  if (!sameRows(applicationMethodRowsFromWorkbench(view.appMethods.entries()), sel.application_methods || [])) {
    snapDiffers('different application methods');
  }
  if (!sameRows(edgeAssemblyRowsFromWorkbench(view.edgeAssemblies.entries()), sel.edge_assemblies || [])) {
    snapDiffers('different edge-assembly answers');
  }
  if (!sameRows(valleyAssemblyRowsFromWorkbench(view.valleyAssemblies.entries()), sel.valley_assemblies || [])) {   // Q2-VALLEY r1
    snapDiffers('different valley-assembly answers');
  }
  if (!sameRows(layerStackRowsFromWorkbench(view.layerStacks.entries()), sel.layer_stacks || [])) {   // FRAME MB-01b Q5-LAYERS r1
    snapDiffers('different layer-stack answers');
  }
  if (!sameRows(localTransitionRowsFromWorkbench((view.localTransitionRepairs || new Map()).entries()),   // FRAME MB-01b OS-LOCAL r1
                sel.localized_transition_repairs || [])) {
    snapDiffers('different localized pitch-break repairs');
  }
  // FRAME MB-01c / Q8-A r1: the shared low-slope objects and the saved inventory twin equal the selection's, record for record
  if (!sameRows(lowSlopeRowsFromWorkbench((view.lowSlope || new Map()).entries()), sel.low_slope_components || [])
      || (view.lowSlope || new Map()).size !== (sel.low_slope_components || []).length) {
    snapDiffers('different shared low-slope objects');
  }
  if (canonical(view.lowSlopeInventory || []) !== canonical(sel.low_slope_marker_inventory || [])) {
    snapDiffers('a different shared low-slope marker inventory');
  }
}

// A snapshot may be absent: page 2 then starts EMPTY (restorePage2FromSnapshot finds nothing to restore). That equals
// the confirmed claim only when the confirmed selection is empty too, so an absent snapshot is accepted only then.
function selectionIsEmpty(sel) {
  if ((sel.localized_transition_repairs || []).length) return false;   // FRAME MB-01b OS-LOCAL r1
  if ((sel.low_slope_components || []).length) return false;           // FRAME MB-01c / Q8-A r1
  return SELECTION_ARRAYS.every((k) => sel[k].length === 0) && sel.eave_iws === null
    && !(sel.excluded_facets || []).length && !(sel.appurtenance_reviews || []).length
    && !(sel.appurtenance_components || []).length       // FRAME AP-04b r2
    && !(sel.chimney_top_components || []).length        // FRAME AP-04c r1
    && !(sel.repair_patch_clusters || []).length         // FRAME MB-01b R4a r1
    && !(sel.field_repairs || []).length && !(sel.field_repair_groups || []).length   // FRAME MB-01b R4b r1
    && !(sel.wall_runs || []).length                     // FRAME MB-01b R5a r1
    && !(sel.application_methods || []).length && !(sel.edge_assemblies || []).length   // FRAME MB-01b Q4-EDGE r1
    && !(sel.valley_assemblies || []).length             // FRAME MB-01b Q2-VALLEY r1
    && !(sel.layer_stacks || []).length;                 // FRAME MB-01b Q5-LAYERS r1
}

// ===================== FRAME AP-03 r1 (M5 / P-A, Owner decision D-AP03-4) — PAGE 4'S WORKBENCH PARITY ===================
// Page 4 holds the report whenever page 2's workbench holds anything the last successful Continue did not carry forward.
// THE test is the one Save claim already applies (snapshotMatchesSelection: every valley pick, transition answer, ridge
// vent, 2-story facet, replaced and excluded facet, review answer, eave answer, XML repair definition — type, name,
// category, power-vent operation, link — every complete hand item field for field — host, position, shape, size, type,
// name, category, repair answer, link — rain caps and chimney-top parts), plus one thing a successful Continue never
// leaves behind: a hand item page 2 cannot send as it stands (isUserAppComplete false), which the derived rows skip.
// Read-only and NON-THROWING: -> {ok: true} or {ok: false, reason}. Anything it cannot read is a difference (fail closed).
// LINKS ARE COMPARED AS MEMBERSHIP, NOT AS IDS (AP-01b r5: a link undone and made again from the other marker carries a
// new group id and bills exactly the same). When the workbench partitions the confirmed markers exactly as the confirmed
// selection does, the workbench's own group ids are carried into a COPY of the selection before the comparison; any other
// partition is compared as it stands, and so is a difference. Save claim's own check is not changed by this.
// Not compared here, by design: the material declaration (predominantSystem / facetSystems / shakeMeasurements) — page 4
// already refuses a changed project declaration (uiSelection.project_config), and a legacy session's snapshot carries
// those keys, which the claim-file reader refuses as a second material authority but which are not a page-2 difference.
const PARITY_IGNORED_SNAPSHOT_KEYS = ['predominantSystem', 'facetSystems', 'shakeMeasurements'];

function parityReason(e) {
  const m = String((e && e.message) || '').replace(' Your current claim is unchanged.', '');
  const d = /does not match the confirmed selection \((.*)\), so going back to page 2/.exec(m);
  if (d) return d[1];
  if (/exclude different facets/.test(m)) return 'different facets marked as not in this scope';
  if (/different measurement of the roof/.test(m)) return 'page 2 holds a different roof';
  const t = m.replace(/^This claim file is (not valid|inconsistent|incomplete) — /, '').replace(/\.$/, '');
  return t ? ('page 2 could not be checked: ' + t) : 'page 2 could not be checked';
}

function parityGroupIds(view, sel) {
  const ids = [];
  const selGroup = new Map();
  const add = (id, g) => { if (!selGroup.has(id)) { ids.push(id); selGroup.set(id, g); } };
  for (const r of sel.appurtenances) if (isObj(r)) add(String(r.penetration_face_id), String(r.group == null ? r.penetration_face_id : r.group));
  for (const r of sel.user_appurtenance_repairs) if (isObj(r)) add(String(r.designator), String(r.group == null ? r.designator : r.group));
  for (const r of (sel.chimney_top_components || [])) if (isObj(r)) add(String(r.marker_id), r.group == null ? String(r.marker_id) : String(r.group));
  const viewGroup = (id) => view.groups.get(id) || id;
  // Relabel ONLY when every confirmed link's membership is fully known and identical: a confirmed marker that was
  // unlinked (its own id) must still be alone on page 2; a confirmed link must have at least two of its members in the
  // confirmed rows, and page 2's link holding that marker must have exactly those members (every page-2 marker counted,
  // billed or not). Anything else — a link to a marker the rows do not list, a member added or removed — is compared as
  // it stands, so a different group id is a difference.
  const viewMembers = (id) => {
    const g = view.groups.get(id);
    if (!g) return [id];
    return Array.from(view.groups.entries()).filter(([, x]) => x === g).map(([m]) => m).sort();
  };
  const selMembers = (id) => ids.filter((m) => selGroup.get(m) === selGroup.get(id)).sort();
  const known = ids.every((id) => {
    const vm = viewMembers(id).join('+');
    if (selGroup.get(id) === id) return vm === id;
    const sm = selMembers(id);
    return sm.length >= 2 && vm === sm.join('+');
  });
  if (!known) return sel;                                                            // compared as is
  const relabel = (rows, idOf, groupFor) => (rows || []).map((r) => (isObj(r) && 'group' in r)
    ? Object.assign({}, r, { group: groupFor(String(idOf(r))) }) : r);
  return Object.assign({}, sel, {
    appurtenances: relabel(sel.appurtenances, (r) => r.penetration_face_id, viewGroup),
    user_appurtenance_repairs: relabel(sel.user_appurtenance_repairs, (r) => r.designator, viewGroup),
    chimney_top_components: sel.chimney_top_components === undefined ? undefined
      : relabel(sel.chimney_top_components, (r) => r.marker_id, viewGroup),   // chimneyTopRowsFromWorkbench: link || own id
  });
}

export function workbenchMatchesConfirmed(snap, selection, xmlText) {
  try {
    if (!isObj(selection)) return { ok: false, reason: 'there is no confirmed selection to compare with page 2' };
    const sel = Object.assign({}, selection);
    delete sel[PROJECT_CONFIG_SELECTION_KEY];
    for (const k of SELECTION_ARRAYS) if (!(k in sel)) sel[k] = [];
    if (!('eave_iws' in sel)) sel.eave_iws = null;
    if (!isObj(snap)) {
      return selectionIsEmpty(sel) ? { ok: true }
        : { ok: false, reason: 'page 2\u2019s workbench is not available to compare with the confirmed scope' };
    }
    const raw = Object.assign({}, snap);
    for (const k of PARITY_IGNORED_SNAPSHOT_KEYS) delete raw[k];
    const view = readSnapshot(raw, xmlText);
    // an item page 2 cannot send as it stands (unfinished, or put back into Move) is named first: the derived rows skip it
    const unfinished = view.items.filter((it) => !isUserAppComplete(it)).map((it) => it.designator);
    if (unfinished.length) return { ok: false, reason: 'unfinished hand item' + (unfinished.length > 1 ? 's ' : ' ') + unfinished.join(', ') };
    // a part (rain cap, collar, chimney-top part) on an XML marker page 2 cannot send as it stands — its repair question
    // unanswered, or an invalid stored choice: the derived rows skip the marker, and Continue refuses it (AP-04b r2a,
    // AP-04c), so a confirmed scope never holds one
    const awaiting = new Set(workbenchChimneyTopAwaiting(raw).filter((id) => !view.items.some((it) => it.designator === id)));
    for (const [id, d] of view.defs.entries()) {
      if (d.repairEvent === true || d.repairEvent === false) continue;
      if ((d.rainCap !== undefined && d.rainCap !== null) || d.collar === true) awaiting.add(String(id));
    }
    if (awaiting.size) {
      const a = Array.from(awaiting).sort(naturalCompare);
      return { ok: false, reason: 'marker' + (a.length > 1 ? 's ' : ' ') + a.join(', ') + ' holding a part, repair question unanswered' };
    }
    // FRAME MB-01b R4a r1: a combined repair patch page 2 holds unconfirmed, or whose members changed since it was confirmed
    const sentPatches = new Set(patchClusterRowsFromWorkbench(view.clusters.entries(), view.defs.entries(), view.items)
      .map((r) => r.cluster_id));
    const openPatches = Array.from(view.clusters.keys()).filter((id) => !sentPatches.has(id)).sort(naturalCompare);
    if (openPatches.length) {
      return { ok: false, reason: 'combined repair patch' + (openPatches.length > 1 ? 'es ' : ' ') + openPatches.join(', ')
        + ' not confirmed' };
    }
    // FRAME MB-01b R4b r1: a field repair or decision page 2 holds unconfirmed (or whose repairs changed since it was
    // confirmed) is not in the confirmed scope — named, so page 4 holds
    const openRepairs = Array.from(view.fieldRepairs.entries()).filter(([, r]) => !isFieldRepairComplete(r)).map(([id]) => id)
      .sort(naturalCompare);
    if (openRepairs.length) {
      return { ok: false, reason: 'field repair' + (openRepairs.length > 1 ? 's ' : ' ') + openRepairs.join(', ') + ' not confirmed' };
    }
    const sentGroups = new Set(fieldRepairGroupRowsFromWorkbench(view.fieldRepairGroups.entries(), view.fieldRepairs.entries())
      .map((r) => r.group_id));
    const openGroups = Array.from(view.fieldRepairGroups.keys()).filter((id) => !sentGroups.has(id)).sort(naturalCompare);
    if (openGroups.length) {
      return { ok: false, reason: 'field-repair decision' + (openGroups.length > 1 ? 's ' : ' ') + openGroups.join(', ')
        + ' not confirmed' };
    }
    snapshotMatchesSelection(view, parityGroupIds(view, sel));
    return { ok: true };
  } catch (e) {
    return { ok: false, reason: parityReason(e) };
  }
}

// Envelope validation + every browser-state invariant. The project's CONTENT (profiles, systems, ids, exclusions
// against the roof, every facet declared, the XML's identity, the selection being computable) is checked by THE
// Python validator, never re-implemented here — this codec resolves no material.
export function decodeClaimObject(obj) {
  if (!isObj(obj)) fail('This is not a claim file.');
  if (LEGACY_CLAIM_FORMATS.includes(obj.format)) {
    fail('This claim was saved by an earlier version of the tool (format "' + obj.format + '", version '
      + String(obj.version || 'unknown') + '). This version saves and opens only the current claim format ('
      + CLAIM_FORMAT + ' schema ' + CLAIM_SCHEMA_VERSION + ') and does not convert older files. Your file has not '
      + 'been changed; re-enter the claim from page 1 to continue it here.');
  }
  if (obj.format !== CLAIM_FORMAT) fail('This is not a claim file for this tool.');
  const ver = obj.schema_version;
  if (typeof ver !== 'number' || !Number.isInteger(ver)) fail('This claim file has no valid schema_version.');
  if (ver > CLAIM_SCHEMA_VERSION) {
    fail('This claim was saved by a newer version of the tool (schema ' + ver + '); this version reads schema '
      + CLAIM_SCHEMA_VERSION + '. Nothing was interpreted.');
  }
  if (ver !== CLAIM_SCHEMA_VERSION) fail('This claim file has an unsupported schema_version (' + ver + ').');
  const state = obj.state;
  if (!isObj(state)) fail('This claim file is incomplete or corrupt — it has no state.');
  const extra = Object.keys(state).filter((k) => !FILE_STATE_KEYS.includes(k));
  if (extra.length) fail('This claim file carries unexpected data (' + extra.join(', ') + ').');
  const pc = state.projectConfig;
  if (!isObj(pc)) fail('This claim file is incomplete — the project configuration is missing.');
  for (const k of HEADER_KEYS) {
    if (!(k in pc)) fail('This claim file is incomplete — the project configuration has no ' + k + '.');
  }
  if (pc.schema_version !== ver) fail('This claim file is inconsistent — its project schema_version differs from the file’s.');
  if (typeof pc.project_id !== 'string' || !pc.project_id.trim()) fail('This claim file is incomplete — the project has no id.');
  if (!isObj(pc.materials) || !isObj(pc.materials.profiles)) fail('This claim file is incomplete — the material profiles are missing.');
  if (!isObj(pc.source) || !isObj(pc.source.facet_structures)) fail('This claim file is incomplete — the measurement source is missing.');
  if (!isObj(pc.selection)) fail('This claim file is incomplete or corrupt — the roof selection is missing.');
  if (PROJECT_CONFIG_SELECTION_KEY in pc.selection) fail('This claim file is corrupt — the selection carries a second project configuration.');
  const cs = state.claimState;
  if (!isObj(cs) || typeof cs.xmlText !== 'string' || !cs.xmlText.trim()) {
    fail('This claim file is incomplete or corrupt — the roof measurement is missing.');
  }
  if ('uiSelection' in cs) fail('This claim file is corrupt — it carries a second copy of the selection.');
  if (cs.shakeMeasurements != null) fail('This claim file is not valid — the claim carries a second material profile (shakeMeasurements).');
  checkSelection(pc.selection, cs.xmlText);
  for (const k of ['page2Payload', 'page2Restore', 'carrierConfirmation', 'reportEvidence']) {
    if (k in state && !isObj(state[k])) fail('This claim file is corrupt — ' + k + ' is not an object.');
  }
  // ---- page 2's intake record: ONE project, ONE roof, ONE soffit (required — page 1 always writes it)
  const pay = state.page2Payload;
  if (!isObj(pay)) fail('This claim file is incomplete — the page-2 intake record is missing.');
  if (pay.projectId !== pc.project_id) {
    fail('This claim file is inconsistent — its page-2 intake belongs to project ' + JSON.stringify(pay.projectId)
      + ', not to this claim’s project ' + JSON.stringify(pc.project_id) + '.');
  }
  if (pay.xmlText !== cs.xmlText) fail('This claim file is inconsistent — its page-2 intake holds a different measurement of the roof than the claim.');
  if ('shakeMeasurements' in pay) fail('This claim file is not valid — the page-2 intake carries a second material profile (shakeMeasurements).');
  const paySoffit = pay.soffitDepthIn === undefined ? null : pay.soffitDepthIn;
  if (paySoffit !== pc.selection.soffit_depth_in) fail('This claim file is inconsistent — the page-2 intake and the confirmed selection disagree on the soffit depth.');
  if ('roofData' in pay) {
    // A DERIVED display copy of the XML (the bridge's roofLayout). It is never written to the session from a file
    // (sessionWritesFor leaves it out); page 1 checks a present copy against the bridge's own layout of this XML
    // (verifyClaimLayout). Here, the geometry-free part: one facet per measured facet, each in its structure.
    const facets = isObj(pay.roofData) && Array.isArray(pay.roofData.facets) ? pay.roofData.facets : null;
    const fs = pc.source.facet_structures;
    const ok = facets && facets.length === Object.keys(fs).length
      && facets.every((f) => isObj(f) && Object.prototype.hasOwnProperty.call(fs, String(f.facet_id))
                             && String(f.structure_id || '') === fs[String(f.facet_id)]);
    if (!ok) fail('This claim file is inconsistent — its page-2 roof layout does not match the project’s measured facets.');
  }
  if ('estimateText' in pay && !isStr(pay.estimateText)) fail('This claim file is not valid — the page-2 intake’s estimate text is unreadable.');
  if ('estimateText' in cs && !isStr(cs.estimateText)) fail('This claim file is not valid — the claim’s estimate text is unreadable.');
  if ('carrierEstimatePresent' in cs && typeof cs.carrierEstimatePresent !== 'boolean') fail('This claim file is not valid — the claim’s estimate flag is unreadable.');
  // ---- page 2's workbench snapshot (ARC-03a r2): readable by page 2, and rebuilding exactly the confirmed selection.
  const snap = state.page2Restore;
  if (isObj(snap)) snapshotMatchesSelection(readSnapshot(snap, cs.xmlText), pc.selection);
  else if (!selectionIsEmpty(pc.selection)) {
    fail('This claim file is incomplete — it has no page-2 workbench snapshot, so page 2 would open empty instead of '
      + 'showing the confirmed selection. Re-save the claim from the current tool.');
  }
  const cc = state.carrierConfirmation;
  if (isObj(cc)) {
    if ('vci' in cc && !isObj(cc.vci)) fail('This claim file is not valid — the claim header must be a record.');
    for (const k of ['rows', 'displayRows']) {
      if (k in cc && (!Array.isArray(cc[k]) || cc[k].some((r) => !isObj(r)))) fail('This claim file is not valid — carrier ' + k + ' must be a list of records.');
    }
    checkPipeJackSizeRecords(cc);
    checkCarrierLineRecords(cc, cs.xmlText, pc.source.record_id);
  }
  if (isObj(state.reportEvidence)) checkEvidence(state.reportEvidence);
  return obj;
}

// ===================== FRAME AP-04b r1b (C1): page 3's carrier pipe-jack size assertions ==========================
// A carrier PIPE_JACK_FLASH line may carry the user's answer to "what size does this line actually cover?" and the
// assertion that it was verified from the carrier's estimate, bound (pipe_jack_binding) to that exact row and to the
// claim's confirmed page-2 pipe-jack facts. The engine recomputes that binding and ignores a stale one; THIS check
// refuses a claim whose record is malformed or contradicts its own line before anything is written, so a crafted file
// can never carry a "verified" size the line itself does not support. A claim saved before r1b has none of these keys
// and loads exactly as before (every carrier pipe-jack line unverified).
export const PIPE_JACK_SIZE_KEYS = ['pipe_jack_size', 'pipe_jack_verified', 'pipe_jack_all_units', 'pipe_jack_binding'];
const PIPE_JACK_SIZE_ENUM = ['UNSPECIFIED', 'GENERIC', 'PIPE_6', 'PIPE_8'];
const PIPE_JACK_BINDING_RE = /^pjv1:[0-9a-f]{32}$/;

function checkPipeJackSizeRecord(r, where) {
  const bad = (why) => fail('This claim file is not valid — a carrier pipe-jack size record (' + where + ') ' + why + '.');
  if (!PIPE_JACK_SIZE_KEYS.some((k) => k in r)) return null;
  const cat = 'category_id' in r ? r.category_id : r.category;
  if (cat !== 'PIPE_JACK_FLASH') bad('is on a line that is not a pipe jack');
  if ('pipe_jack_size' in r && !PIPE_JACK_SIZE_ENUM.includes(r.pipe_jack_size)) bad('names an unsupported size');
  if ('pipe_jack_verified' in r && typeof r.pipe_jack_verified !== 'boolean') bad('has an unreadable verification flag');
  if ('pipe_jack_all_units' in r && typeof r.pipe_jack_all_units !== 'boolean') bad('has an unreadable every-unit flag');
  if ('pipe_jack_binding' in r && !(isStr(r.pipe_jack_binding) && PIPE_JACK_BINDING_RE.test(r.pipe_jack_binding))) bad('has a malformed binding');
  if (r.pipe_jack_verified === true) {
    const qty = Number(r.qty);
    if (!['GENERIC', 'PIPE_6', 'PIPE_8'].includes(r.pipe_jack_size)) bad('is marked verified without a size');
    if (!('pipe_jack_binding' in r)) bad('is marked verified without a binding');
    if (r.unit !== 'EA' || !Number.isFinite(qty) || !(qty > 0)) bad('is marked verified on a line that is not a count of EA');
    if (qty > 1 && r.pipe_jack_all_units !== true) bad('verifies one size for several units without confirming every unit');
  } else if ('pipe_jack_binding' in r) {
    bad('carries a binding without a verification');
  }
  if ('category_id' in r && !isStr(r.description)) bad('has no carrier wording');
  return r.pipe_jack_verified === true ? r.pipe_jack_size + '|' + r.pipe_jack_binding : null;
}

function checkPipeJackSizeRecords(cc) {
  const shown = new Set();
  for (const r of (Array.isArray(cc.displayRows) ? cc.displayRows : [])) {
    const k = checkPipeJackSizeRecord(r, 'page-3 line');
    if (k) shown.add(k);
  }
  for (const r of (Array.isArray(cc.rows) ? cc.rows : [])) {
    const k = checkPipeJackSizeRecord(r, 'compared line');
    // the compared line's verification must be one page 3 actually shows: never a verification the user never saw
    if (k && !shown.has(k)) fail('This claim file is not valid — a compared carrier pipe-jack line is marked verified, but no page-3 line shows that verification.');
  }
}

// ===================== FRAME IMPFIX1: page 3's optional line records ================================================
// Source line, building and activity records are OPTIONAL: a claim saved before them has none and loads as before, and nothing is
// added to it. A record that IS present must have the shape page 3 writes, or the file is refused before anything is written.
// Whether a building is on this roof is not refused here: page 3 clears one that is not, and the engine withholds the comparison.
// Repeated row ids are not refused either (older claims can hold them): page 3 gives the later row a new one.
const ACTIVITY_BASIS_ENUM = ['STATED', 'TYPED', 'USER', 'SIDE', 'BARE', 'UNCLEAR'];
const optional = (o, k, ok) => !(k in o) || o[k] === null || ok(o[k]);

function readingOk(r) {
  return isObj(r) && optional(r, 'op', isStr) && optional(r, 'basis', (v) => ACTIVITY_BASIS_ENUM.includes(v))
    && optional(r, 'qty', isNum) && optional(r, 'unit', isStr);
}

function checkCarrierLineRecord(r, where) {
  const bad = (why) => fail('This claim file is not valid — a carrier line record (' + where + ') ' + why + '.');
  for (const k of ['structure', 'structure_id', 'structure_basis', 'previous_structure', 'source_structure', 'source_line']) {
    if (!optional(r, k, isStr)) bad('has an unreadable ' + k.replace(/_/g, ' '));
  }
  if (!optional(r, 'structure_basis', (v) => v === 'USER')) bad('has an unknown building confirmation');
  if (r.structure_basis === 'USER' && !('structure_id' in r ? r.structure_id : r.structure)) bad('confirms a building it does not name');
  if (!optional(r, 'building_review', (v) => v === true)) bad('has an unreadable building review flag');
  if (!optional(r, 'activity_read', readingOk)) bad('has an unreadable first activity reading');
  if (!optional(r, 'activity', (a) => readingOk(a) && optional(a, 'line', isStr) && optional(a, 'read', readingOk))) {
    bad('has an unreadable activity record');
  }
  if (!optional(r, 'source', (list) => Array.isArray(list) && list.every((s) => readingOk(s) && isStr(s.line)
      && isStr(s.description) && isStr(s.unit) && optional(s, 'heading', isStr) && optional(s, 'id', isStr)))) bad('has an unreadable source line');
  // FRAME IMPFIX2: sections, line overrides, structures outside this analysis, and what a line said before it was changed
  for (const k of ['section', 'read_op', 'outside_name', 'line_origin', 'roof_inventory']) {
    if (!optional(r, k, isStr)) bad('has an unreadable ' + k.replace(/_/g, ' '));
  }
  if (!optional(r, 'assigned_by', (v) => v === 'SECTION' || v === 'LINE')) bad('does not say how its building was chosen');
  if (!optional(r, 'op_by', (v) => v === 'USER')) bad('has an unknown activity choice');
  if (!optional(r, 'line_origin', (v) => v === 'HAND' || v === 'ESTIMATE')) bad('has an unknown origin');
  if (!optional(r, 'source_ids', (v) => Array.isArray(v) && v.every(isStr))) bad('has unreadable source references');
  if (!optional(r, 'earlier', (v) => isObj(v) && isStr(v.desc) && isStr(v.unit) && optional(v, 'qty', isNum))) bad('has an unreadable earlier wording');
  // FRAME IMPFIX9: a line that is not settled, what the user decided on it, and a section whose building the estimate leaves open
  if (!optional(r, 'hold', (v) => isObj(v) && isStr(v.reason) && Array.isArray(v.with) && v.with.every(isStr) && typeof v.counted === 'boolean')) {
    bad('has an unreadable hold');
  }
  // FRAME IMPFIX10: the earlier decision on a line that is open again, and an earlier building or outside choice that has to be checked
  if (isObj(r.hold) && !optional(r.hold, 'was', (v) => v === 'LEFT_OUT' || v === 'COUNTED')) bad('has an unreadable earlier decision');
  if (!optional(r, 'recheck', (v) => isObj(v) && (isStr(v.outside) || isStr(v.building)))) bad('has an unreadable earlier choice');
  if (isObj(r.recheck) && (r.structure_basis === 'USER' || r.disposition === 'outside')) bad('keeps a choice that is still to be checked');
  if (!optional(r, 'contribution_hold', isStr)) bad('has an unreadable hold');
  if (!optional(r, 'section_uncertain', (v) => v === true)) bad('has an unreadable section record');
  for (const k of ['source_wording', 'source_ops']) {
    if (!optional(r, k, (v) => Array.isArray(v) && v.every(isStr))) bad('has unreadable source wording');
  }
  if (r.disposition === 'left_out' && (r.in_scope === true || !isObj(r.hold))) bad('is left out without a reason to decide on it');
  if (!optional(r, 'before_outside', (v) => isObj(v) && optional(v, 'disposition', isStr) && optional(v, 'structure', isStr))) {
    bad('has an unreadable earlier disposition');
  }
  const outside = r.disposition === 'outside' || r.disposition === 'OUTSIDE_ANALYSIS';
  if (outside && !(isStr(r.outside_name) && r.outside_name.trim())) bad('is outside the analysis but names no structure');
  if (!outside && r.outside_name) bad('names a structure outside the analysis but is not marked so');
  if (outside && (r.in_scope === true || r.structure_basis === 'USER')) bad('is both outside the analysis and in it');
}

// FRAME IMPFIX2: one estimate line stands behind one row; and the lines page 3 shows as outside the analysis are the ones the report is
// told about, by the same names.
function checkOutsideAndSources(cc) {
  const shown = Array.isArray(cc.displayRows) ? cc.displayRows : [], sent = Array.isArray(cc.rows) ? cc.rows : [];
  const once = (ids, where) => {
    const all = ids.filter(isStr);
    if (new Set(all).size !== all.length) fail('This claim file is not valid — one estimate line is used by two ' + where + '.');
  };
  once(shown.flatMap((r) => (Array.isArray(r.source) ? r.source.map((s) => s.id) : [])), 'page-3 lines');
  once(sent.flatMap((r) => (Array.isArray(r.source_ids) ? r.source_ids : [])), 'compared lines');
  // FRAME IMPFIX9: a line page 3 shows as not settled is never carried to the report as settled
  const open = new Set(shown.filter((r) => isObj(r.hold) && r.hold.counted !== true)
    .flatMap((r) => (Array.isArray(r.source) ? r.source.map((s) => s.id) : [])).filter(isStr));
  if (sent.some((r) => !r.contribution_hold && r.disposition == null && (Array.isArray(r.source_ids) ? r.source_ids : []).some((id) => open.has(id)))) {
    fail('This claim file is inconsistent — a carrier line that is still to be decided is carried to the report as decided.');
  }
  const names = (list, mark) => JSON.stringify(list.filter((r) => r.disposition === mark).map((r) => r.outside_name).sort());
  if (names(shown, 'outside') !== names(sent, 'OUTSIDE_ANALYSIS')) {
    fail('This claim file is inconsistent — the lines outside the analysis are not the ones carried to the report.');
  }
}

// FRAME IMPFIX5 (F05): page 3's record that a supplied estimate was reviewed and no line applies to this roof repair. It is valid only as
// page 3 writes it: every shown line set by the user to not roof or outside this analysis, no line sent for comparison, and one review
// row for exactly those lines. A file saved without it loads as before; nothing is added, and page 4 asks for the review.
export const ESTIMATE_REVIEW_MARK = 'REVIEWED_NO_APPLICABLE_ROOFING';
const ESTIMATE_REVIEW_BASIS = ['EVERY_LINE_READ', 'USER_CHECKED_WHOLE_ESTIMATE'];

export function estimateReviewed(cc) {
  if (!isObj(cc) || cc.mode !== 'reviewed-outside' || !isObj(cc.review) || !ESTIMATE_REVIEW_BASIS.includes(cc.review.basis)) return false;
  const shown = Array.isArray(cc.displayRows) ? cc.displayRows : [], sent = Array.isArray(cc.rows) ? cc.rows : [];
  const marks = sent.filter((r) => isObj(r) && r.disposition === ESTIMATE_REVIEW_MARK);
  return shown.length > 0 && shown.every((r) => isObj(r) && r.in_scope !== true && r.disposition_asserted === true
      && ['exterior', 'interior', 'outside', 'left_out'].includes(r.disposition))
    && shown.some((r) => r.disposition !== 'left_out')                       // FRAME IMPFIX9: lines left out alone are not a review
    && marks.length === 1 && marks[0].reviewed_lines === shown.length && cc.review.lines === shown.length
    && sent.every((r) => r === marks[0] || r.disposition === 'OUTSIDE_ANALYSIS');
}

// FRAME IMPFIX7 (Q-01): does the review rest on evidence in this record? "Every line was read" needs a complete reading, every line read
// still in the list by its own source reference, and no line deleted, typed in or of unknown origin. The user's own whole-estimate check
// stands wherever at least one line was read. A record saved without this evidence still opens; page 4 then asks for page 3 again, which
// reads the estimate anew. Nothing is filled in for it.
export function estimateReviewStands(cc) {
  if (!estimateReviewed(cc) || !['PARSED', 'PARSED_PARTIAL'].includes(cc.parseStatus)) return false;
  const sources = cc.displayRows.map((r) => (Array.isArray(r.source) ? r.source : null));
  const ids = sources.flatMap((s) => (s || []).map((x) => x.id));
  const known = isObj(cc.reading) ? cc.reading : null;
  // FRAME IMPFIX10: on either basis. Lines an earlier version set aside without a decision were never shown to the user who ticked.
  if (!estimateRowsCurrent(cc)) return false;
  if (cc.review.basis === 'USER_CHECKED_WHOLE_ESTIMATE') return known ? known.lines > 0 : ids.length > 0;
  // FRAME IMPFIX8 (H1): and a record that no numbered line was left unread. A save from before that record existed has none.
  return known !== null && known.numbersRun === true && known.listed === true && Array.isArray(known.unread) && known.unread.length === 0
    && !(cc.droppedLines > 0) && sources.every((s) => s && s.length > 0)
    && ids.length === known.lines && new Set(ids).size === ids.length && ids.every((id) => /^o[1-9][0-9]*$/.test(String(id)));
}

// FRAME IMPFIX9: were these lines confirmed with each line's own place in the estimate recorded (reading.identity 2)? Before that, a line
// printed twice could count twice, and a repeat, a sample page or a restarted section could be lost or merged. Such a save still opens, but its
// lines are read again on page 3 before anything is compared. No estimate, or one with no readable line, has nothing to read again.
export const READING_IDENTITY = 2;
export function estimateRowsCurrent(cc) {
  if (!isObj(cc) || cc.parseStatus === 'NONE_ATTACHED' || cc.parseStatus === 'TEXT_LAYER_ABSENT') return true;
  if (cc.estimateAttached === false && !cc.parseStatus) return true;
  if (!isObj(cc.reading)) return false;
  if (cc.reading.lines === 0) return true;
  // FRAME IMPFIX10: an earlier version could take lines as sample text (reading.sample) with no decision, and could place the lines after
  // such a page under the wrong building. Only those saves are read again; any other save of this identity stands.
  const guide = (Array.isArray(cc.reading.sample) && cc.reading.sample.length > 0)
    || (cc.reading.guideHeld !== true && (Array.isArray(cc.displayRows) ? cc.displayRows : []).some((r) => isObj(r) && isObj(r.hold) && r.hold.reason === 'SAMPLE_PAGE'));
  return cc.reading.identity === READING_IDENTITY && !guide;
}

// FRAME IMPFIX7 (M3): why a comparison may not cover the whole supplied estimate; null when nothing says so. Only what page 3 recorded is
// used. No estimate is not a limit.
export function estimateReadLimit(cc) {
  if (!isObj(cc) || cc.parseStatus === 'NONE_ATTACHED' || (cc.estimateAttached === false && !cc.parseStatus)) return null;
  const known = isObj(cc.reading) ? cc.reading : null;
  if (cc.parseStatus === 'TEXT_LAYER_ABSENT' || (known && known.lines === 0)) return 'NOT_READ';
  if (cc.droppedLines > 0 || (known && known.listed === false)) return 'LINES_NOT_LISTED';
  // FRAME IMPFIX8 (H1): by the lines alone; PARSED_PARTIAL can mean only that a header field was not found
  if (known && (known.numbersRun !== true || (Array.isArray(known.unread) && known.unread.length > 0))) return 'PARTLY_READ';
  return known && estimateRowsCurrent(cc) && known.listed === true && Array.isArray(known.unread) && ['PARSED', 'PARSED_PARTIAL'].includes(cc.parseStatus) ? null : 'NOT_RECORDED';
}

function checkEstimateReview(cc) {
  const marked = Array.isArray(cc.rows) && cc.rows.some((r) => r.disposition === ESTIMATE_REVIEW_MARK);
  if ((marked || cc.mode === 'reviewed-outside' || cc.review != null) && !estimateReviewed(cc)) {
    fail('This claim is inconsistent — it says the carrier estimate was reviewed and does not apply, but its lines do not support that.');
  }
  if (!optional(cc, 'droppedLines', (v) => Number.isSafeInteger(v) && v >= 0)) fail('This claim file is not valid — its count of deleted estimate lines is unreadable.');
  if (!optional(cc, 'droppedIds', (v) => Array.isArray(v) && v.every(isStr))) fail('This claim file is not valid — its record of deleted estimate lines is unreadable.');   // IMPFIX9
  if (!optional(cc, 'reading', (v) => isObj(v) && Number.isSafeInteger(v.lines) && v.lines >= 0 && typeof v.numbersRun === 'boolean'   // IMPFIX7
      && optional(v, 'listed', (x) => typeof x === 'boolean')
      && optional(v, 'identity', (x) => Number.isSafeInteger(x))                                                                          // IMPFIX9
      && optional(v, 'guideHeld', (x) => x === true)                                                                                       // IMPFIX10
      && optional(v, 'sample', (x) => Array.isArray(x) && x.every((u) => isObj(u) && isStr(u.ref) && isStr(u.line) && isStr(u.description)))
      && optional(v, 'unread', (x) => Array.isArray(x) && x.every((u) => isObj(u) && isStr(u.ref) && isStr(u.line) && isStr(u.reason)    // IMPFIX8
        && isStr(u.description))))) fail('This claim file is not valid — its record of what was read from the estimate is unreadable.');
}

// FRAME IMPFIX6: the project's identity of the measurement text ('sha256:…', project_config source.record_id), written by page 3 on every row
// it sends. Rows saved before it have none and load as before; one that names another measurement is refused.
const MEASUREMENT_ID_RE = /^sha256:[0-9a-f]{64}$/;
function checkMeasurementIds(cc, recordId) {
  for (const r of (Array.isArray(cc.rows) ? cc.rows : [])) {
    if (!optional(r, 'measurement_id', (v) => isStr(v) && MEASUREMENT_ID_RE.test(v))) fail('This claim file is not valid — a carrier line names an unreadable roof measurement.');
    if (isStr(r.measurement_id) && r.measurement_id !== recordId) fail('This claim is inconsistent — a carrier line was confirmed for a different roof measurement.');
  }
}

// Is the review row bound to this measurement? A review saved before the identity was written is not: page 4 then asks for page 3 again,
// and the claim still opens. A claim with no project identity at all (older sessions) relies on roofKey, the exact text, instead.
export function estimateReviewBound(cc, recordId) {
  const mark = (Array.isArray(cc && cc.rows) ? cc.rows : []).find((r) => isObj(r) && r.disposition === ESTIMATE_REVIEW_MARK);
  if (!mark) return false;
  return isStr(recordId) ? mark.measurement_id === recordId : (mark.measurement_id == null && isStr(cc.roofKey));
}

function checkCarrierLineRecords(cc, xmlText, recordId) {
  for (const r of (Array.isArray(cc.displayRows) ? cc.displayRows : [])) checkCarrierLineRecord(r, 'page-3 line');
  for (const r of (Array.isArray(cc.rows) ? cc.rows : [])) checkCarrierLineRecord(r, 'compared line');
  if (!optional(cc, 'roofKey', isStr)) fail('This claim file is not valid — its carrier confirmation names an unreadable roof.');
  checkOutsideAndSources(cc);
  checkEstimateReview(cc);
  checkMeasurementIds(cc, recordId);
  if (carrierLinesAwaitReview(cc, xmlText)) {
    fail('This claim is inconsistent — its carrier lines were confirmed for a different roof measurement.');
  }
}

// The session writes a validated claim produces: key -> JSON string. Pure; nothing is written here.
export function sessionWritesFor(obj) {
  const st = obj.state;
  const header = headerOf(st.projectConfig);
  const uiSelection = Object.assign({}, st.projectConfig.selection, { [PROJECT_CONFIG_SELECTION_KEY]: header });
  const claimState = Object.assign({}, st.claimState, { uiSelection });
  const writes = {
    projectConfig: JSON.stringify(header),
    claimState: JSON.stringify(claimState),
    page2Selection: JSON.stringify(uiSelection),
  };
  for (const k of ['page2Restore', 'carrierConfirmation', 'reportEvidence']) {
    if (st[k] !== undefined) writes[k] = JSON.stringify(st[k]);
  }
  // ARC-03a r2: the roof layout is DERIVED — a file's copy is never written. The only layout a load writes is the one
  // the bridge built from this file's own XML and verifyClaimLayout() accepted; without it the session carries none,
  // and page 1 rebuilds it from the XML through the bridge before showing the roof.
  const payload = Object.assign({}, st.page2Payload);
  delete payload.roofData;
  if (VERIFIED_LAYOUT.has(obj)) payload.roofData = VERIFIED_LAYOUT.get(obj);
  writes.page2Payload = JSON.stringify(payload);
  const ev = st.reportEvidence;
  const pending = (ev && Array.isArray(ev.photos)) ? ev.photos.map((p) => p.name || '(unnamed photo)') : [];
  writes.loadNotice = JSON.stringify({ fromVersion: CLAIM_FORMAT + ' schema ' + obj.schema_version,
    runningVersion: CLAIM_FORMAT + ' schema ' + CLAIM_SCHEMA_VERSION, versionMismatch: false, photosPending: pending });
  return writes;
}

// ============================================================= the roof layout and the snapshot ON THIS ROOF (r2)
// page2Payload.roofData is a DERIVED display copy of the XML (the bridge's roofLayout). A file's copy is never written
// to the session: sessionWritesFor() leaves it out, and the only layout a load writes is the one page 1 has the
// bridge build from the file's own XML, after verifyClaimLayout() has accepted the file against it. Page 1 calls this
// between THE Python validator and the commit; it refuses (nothing written):
//   * a file whose own roofData is not exactly that layout (an altered or foreign copy is never shown as this roof);
//   * a snapshot naming a valley, facet, penetration, transition or ridge that is not on this roof;
//   * a snapshot from which page 2, on this roof, would rebuild a selection other than the confirmed one.
const VERIFIED_LAYOUT = new WeakMap();

export function verifyClaimLayout(obj, layout) {
  if (!isObj(layout) || !Array.isArray(layout.facets) || !layout.facets.length) {
    fail('The claim’s roof measurement could not be laid out, so the claim cannot be checked.');
  }
  const st = obj.state;
  const pay = st.page2Payload;
  if ('roofData' in pay && canonical(pay.roofData) !== canonical(layout)) {
    fail('This claim file is inconsistent — its saved roof layout is not the layout of its own roof measurement '
      + '(the copy was altered, or made by a different build). Re-save the claim from the current tool.');
  }
  const sel = st.projectConfig.selection;
  if (isObj(st.page2Restore)) snapshotMatchesRoof(readSnapshot(st.page2Restore, st.claimState.xmlText), sel, layout);
  VERIFIED_LAYOUT.set(obj, layout);
  return obj;
}

function snapshotMatchesRoof(view, sel, layout) {
  const list = (k) => (Array.isArray(layout[k]) ? layout[k] : []);
  const facets = new Map(list('facets').map((f) => [String(f.facet_id), f]));
  const valleyIds = new Set(list('valleys').map((v) => String(v.valley_id)));
  const transitionIds = new Set(list('transitions').map((t) => String(t.edge_id)));
  const ridgeIds = new Set(list('ridges').map((r) => String(r.edge_id)));
  const pens = list('penetrations');
  const penIds = new Set(pens.map((p) => String(p.penetration_id || '')));
  const notOnRoof = (what) => fail('This claim file is inconsistent — its page-2 workbench snapshot names ' + what
    + ', which is not on this roof.');
  for (const [v, faces] of view.valleys) {
    if (!valleyIds.has(v)) notOnRoof('valley ' + v);
    for (const f of faces) if (!facets.has(f)) notOnRoof('facet ' + f);
  }
  for (const id of view.transitions.keys()) if (!transitionIds.has(id)) notOnRoof('transition ' + id);
  for (const id of (view.widths || new Map()).keys()) if (!transitionIds.has(id)) notOnRoof('pitch break ' + id);   // R3a r1
  for (const id of (view.splices || new Map()).keys()) if (!transitionIds.has(id)) notOnRoof('pitch break ' + id);   // R3a-OS r1
  for (const id of (view.mixed || new Map()).keys()) if (!transitionIds.has(id)) notOnRoof('pitch break ' + id);   // R3c r1
  for (const id of view.ridges.keys()) if (!ridgeIds.has(id)) notOnRoof('ridge ' + id);
  for (const id of view.defs.keys()) if (!penIds.has(id)) notOnRoof('penetration ' + id);
  for (const id of view.high.concat(view.replaced, view.excluded)) if (!facets.has(id)) notOnRoof('facet ' + id);
  for (const it of view.items) if (!facets.has(it.hostFacetId)) notOnRoof('host facet ' + it.hostFacetId);
  const markerIds = new Set(Array.from(penIds).concat(view.items.map((it) => it.designator)));
  for (const id of view.groups.keys()) if (!markerIds.has(id)) notOnRoof('appurtenance ' + id);
  for (const [cid, c] of view.clusters.entries()) {                         // FRAME MB-01b R4a r1
    if (!facets.has(String(c.hostFacetId))) notOnRoof('host facet ' + c.hostFacetId + ' of combined repair patch ' + cid);
    for (const m of c.members) if (!markerIds.has(String(m.marker_id))) notOnRoof('appurtenance ' + m.marker_id);
  }
  for (const [id, r] of view.fieldRepairs.entries()) {                      // FRAME MB-01b R4b r1
    if (!facets.has(String(r.hostFacetId))) notOnRoof('host facet ' + r.hostFacetId + ' of field repair ' + id);
  }
  for (const [gid, g] of view.fieldRepairGroups.entries()) {                // FRAME MB-01b R4b r1
    if (!facets.has(String(g.hostFacetId))) notOnRoof('host facet ' + g.hostFacetId + ' of field-repair decision ' + gid);
    for (const m of g.members) if (!view.fieldRepairs.has(String(m))) snapInvalid('names a field repair ' + m + ' it does not hold');
  }
  for (const [lid, r] of view.wallRuns.entries()) {                         // FRAME MB-01b R5a r1
    for (const h of String(r.hostFacetId).split('+')) if (!facets.has(h)) notOnRoof('host facet ' + h + ' of wall run ' + lid);
  }
  for (const fid of view.appMethods.keys()) {                               // FRAME MB-01b Q4-EDGE r1
    if (!facets.has(String(fid))) notOnRoof('facet ' + fid + ' of an application-method answer');
  }
  for (const [lid, r] of view.edgeAssemblies.entries()) {                   // FRAME MB-01b Q4-EDGE r1
    if (!facets.has(String(r.hostFacetId))) notOnRoof('host facet ' + r.hostFacetId + ' of edge run ' + lid);
  }
  for (const [rid, r] of view.valleyAssemblies.entries()) {                 // FRAME MB-01b Q2-VALLEY r1
    for (const h of r.hostFacetIds) if (!facets.has(String(h))) notOnRoof('host facet ' + h + ' of valley run ' + rid);
  }
  for (const [aid, r] of view.layerStacks.entries()) {                      // FRAME MB-01b Q5-LAYERS r1
    for (const f of r.facets) if (!facets.has(String(f.faceId))) notOnRoof('facet ' + f.faceId + ' of layer-stack answer ' + aid);
  }
  const _ltEdges = new Set((Array.isArray(layout.transitions) ? layout.transitions : []).map((t) => String(t.edge_id)));
  for (const [lid, r] of (view.localTransitionRepairs || new Map()).entries()) {   // FRAME MB-01b OS-LOCAL r1
    if (!_ltEdges.has(String(r.edgeId))) notOnRoof('pitch break ' + r.edgeId + ' of localized pitch-break repair ' + lid);
  }

  // Compared field for field, except `label`: a label is display text page 2 derives from the roof, not a choice —
  // the snapshot holds none, and the engine reads the confirmed selection's own.
  const rebuilt = selectionFromSnapshot(view, layout, facets);
  const unlabelled = (rows) => (rows || []).map((r) => (isObj(r) ? withoutKeys(r, ['label']) : r));
  for (const k of ['valley_intersections', 'notches', 'appurtenances', 'user_appurtenance_repairs', 'replaced_facets',
                   'appurtenance_components',                 // FRAME AP-04b r2: rain caps, hosts on this roof
                   'chimney_top_components',                  // FRAME AP-04c r1: chimney-top parts, hosts on this roof
                   'repair_patch_clusters',                   // FRAME MB-01b R4a r1: combined repair patches
                   'field_repairs', 'field_repair_groups',    // FRAME MB-01b R4b r1: field repairs and decisions
                   'wall_runs',                               // FRAME MB-01b R5a r1: wall-run answers
                   'application_methods', 'edge_assemblies']) {   // FRAME MB-01b Q4-EDGE r1
    if (!sameRows(unlabelled(rebuilt[k]), unlabelled(sel[k] || []))) snapDiffers('on this roof it rebuilds different ' + k.replace(/_/g, ' '));
  }
  if (!sameRows(unlabelled(rebuilt.valley_assemblies), unlabelled(sel.valley_assemblies || []))) {   // FRAME MB-01b Q2-VALLEY r1
    snapDiffers('on this roof it rebuilds different valley assemblies');
  }
  if (!sameRows(rebuilt.layer_stacks, sel.layer_stacks || [])) {                                        // FRAME MB-01b Q5-LAYERS r1
    snapDiffers('on this roof it rebuilds different layer stacks');
  }
  if (!sameRows(localTransitionRowsFromWorkbench((view.localTransitionRepairs || new Map()).entries()),   // FRAME MB-01b OS-LOCAL r1
                sel.localized_transition_repairs || [])) {
    snapDiffers('on this roof it rebuilds different localized pitch-break repairs');
  }
  // FRAME MB-01c / Q8-A r1 (Director C2): the COMPLETE marker inventory, rebuilt from THIS roof's measured penetrations, every saved
  // definition and link, and every complete hand item — the only place a non-repair XML member is checked. It must equal the
  // selection's inventory exactly (no omitted member, no extra row); every object facet must be on this roof.
  if ((sel.low_slope_components || []).length) {
    const lsRecords = lowSlopeRowsFromWorkbench((view.lowSlope || new Map()).entries());
    for (const r of lsRecords) for (const f of r.facets) if (!facets.has(String(f))) notOnRoof('facet ' + f + ' of shared low-slope object ' + r.object_id);
    // Q8-23 (round-3 correction): an XML host must be one of THIS roof's measured penetrations — page 2 can bind no other marker, so a
    // record naming an absent one is a crafted file, refused here on page 1 before anything is written (the engine would refuse it too).
    for (const r of lsRecords) {
      for (const h of r.hosts) {
        if (h.source === 'XML' && !penIds.has(String(h.marker_id))) {
          snapDiffers('shared low-slope object ' + r.object_id + ' binds marker ' + h.marker_id + ', which has no definition on this roof');
        }
      }
    }
    const rebuiltInv = lowSlopeInventoryRows(pens.map((p) => [String(p.penetration_id || ''), String(p.host_facet_id || '')]),
      (id) => (view.defs.has(id) ? view.defs.get(id) : null), (id) => view.groups.get(String(id)) || null,
      view.items.filter(isUserAppComplete), lsRecords);
    if (canonical(rebuiltInv) !== canonical(sel.low_slope_marker_inventory || [])) {
      snapDiffers('on this roof it rebuilds a different shared low-slope marker inventory');
    }
  }
}

// What page 2's buildUiSelection() rebuilds, on this roof, for the snapshot-derived keys — the same steps in the same
// order (valley picks -> merged-slope notches; replaced facets drop their picks; XML penetrations in layout order;
// complete user items; chimney size = the override for the group's signature, else the size its combined footprint
// suggests). The geometry is the bridge's layout, read exactly as page 2 reads it.
function selectionFromSnapshot(view, layout, facets) {
  const slopes = Array.isArray(layout.merged_slopes) ? layout.merged_slopes : [];
  const faceLabel = (id) => { const f = facets.get(String(id)); return (f && (f.designator || f.facet_id)) || String(id); };
  const valley_intersections = [];
  const collectedBySlope = new Map();
  const slopeForPick = (faceId, valleyId) => slopes.find((slope) => {
    const members = Array.isArray(slope.member_face_ids) ? slope.member_face_ids.map(String) : [];
    const valleys = Array.isArray(slope.valley_line_ids) ? slope.valley_line_ids.map(String) : [];
    return members.includes(String(faceId)) && valleys.includes(String(valleyId));
  });
  const sortedIds = Array.from(view.valleys.keys()).filter((v) => view.valleys.get(v).size).sort(naturalCompare);
  for (const valleyId of sortedIds) {
    for (const faceId of Array.from(view.valleys.get(valleyId)).sort(naturalCompare)) {
      const slope = slopeForPick(faceId, valleyId);
      if (slope) {
        const key = (slope.member_face_ids || []).map(String).sort(naturalCompare).join('+');
        if (!collectedBySlope.has(key)) {
          collectedBySlope.set(key, { member_face_ids: (slope.member_face_ids || []).map(String), valley_ids: new Set() });
        }
        collectedBySlope.get(key).valley_ids.add(String(valleyId));
      } else {
        valley_intersections.push({ face_id: faceId, valley_id: valleyId, claim_valley_lf: true });
      }
    }
  }
  const notches = [];
  for (const entry of collectedBySlope.values()) {
    notches.push({ label: `Notch ${entry.member_face_ids.join('+')}`, member_face_ids: entry.member_face_ids,
                   valley_ids: Array.from(entry.valley_ids).sort(naturalCompare) });
  }
  const replaced_facets = Array.from(view.replaced).sort(naturalCompare)
    .map((id) => ({ face_id: String(id), label: `Slope ${faceLabel(id)}` }));
  const replacedIds = new Set(replaced_facets.map((r) => r.face_id));

  // appurtenance markers, groups and chimney sizes, as page 2 keys them
  const markers = [];
  for (const pen of (Array.isArray(layout.penetrations) ? layout.penetrations : [])) {
    const id = String(pen.penetration_id || '');
    const def = view.defs.get(id);
    if (!def || !def.type) continue;
    markers.push({ id, kind: 'xml', areaSF: Number(pen.area_SF || 0) });
  }
  for (const it of view.items) {
    if (!it.type || !it.hostFacetId) continue;
    markers.push({ id: String(it.designator), kind: 'user',
                   areaSF: it.shape === 'dimensioned' ? Number(it.width || 0) * Number(it.height || 0) : 0 });
  }
  const groupMembers = (mid) => {
    const gid = view.groups.get(String(mid)) || null;
    if (!gid) return [String(mid)];
    const out = [];
    for (const [m, g] of view.groups.entries()) if (g === gid) out.push(m);
    return out.length ? out.sort(naturalCompare) : [String(mid)];
  };
  const markerArea = (mid) => { const m = markers.find((x) => x.id === String(mid)); return m ? m.areaSF : 0; };
  const chimneySize = (mid) => view.sizes.get(groupMembers(mid).slice().sort(naturalCompare).join('+'))
    || suggestSizeFromArea(groupMembers(mid).map(markerArea).reduce((a, b) => a + b, 0));

  const appurtenances = [];
  for (const pen of (Array.isArray(layout.penetrations) ? layout.penetrations : [])) {
    const id = String(pen.penetration_id || '');
    const def = view.defs.get(id) || { type: '', repairEvent: null, otherLabel: '', otherCategory: '', operation: '' };
    if (def.repairEvent !== true || !def.type) continue;
    const host = String(pen.host_facet_id || '');
    const userType = def.type || 'Appurtenance';
    const row = { label: `${typeDisplayLabel(userType, def.otherLabel)} on ${faceLabel(host)}`, host_face_id: host,
                  penetration_face_id: id, kind_label: String(userType).toUpperCase(),
                  group: view.groups.get(id) || id, contacted: true };
    if (String(userType).toUpperCase() === 'CHIMNEY') row.size_class = chimneySize(id);
    if (String(userType).toUpperCase() === 'OTHER') {
      row.other_label = String(def.otherLabel || '').trim();
      row.other_category = String(def.otherCategory || '').trim() || null;
    }
    if (isPowerVentType(userType)) row.operation = String(def.operation || '').toUpperCase();
    appurtenances.push(row);
  }
  const user_appurtenance_repairs = view.items.filter(isUserAppComplete).map((it) => {
    const row = userRowFor(it, view);
    if (String(it.type || '').toUpperCase() === 'CHIMNEY') row.size_class = chimneySize(it.designator);
    return row;
  });
  // FRAME AP-04b r2: the rain caps, with each XML marker's host as THIS roof's layout places it
  const penHost = new Map((Array.isArray(layout.penetrations) ? layout.penetrations : [])
    .map((p) => [String(p.penetration_id || ''), String(p.host_facet_id || '')]));
  const appurtenance_components = rainCapRowsFromWorkbench(view.defs.entries(), view.items,
                                                           (id) => (penHost.has(id) ? penHost.get(id) : null));
  // FRAME AP-04c r1: the chimney-top parts, each XML marker's host as THIS roof's layout places it (page 2 drops a row whose
  // XML host it cannot find, exactly as here)
  const chimney_top_components = chimneyTopRowsFromWorkbench(view.defs.entries(), view.items,
    (id) => (penHost.has(id) ? penHost.get(id) : null), (id) => view.groups.get(String(id)) || null)
    .filter((r) => r.host_face_id);
  // FRAME MB-01b R4a r1: the confirmed, unchanged combined repair patches (page 2's own derivation)
  const repair_patch_clusters = patchClusterRowsFromWorkbench(view.clusters.entries(), view.defs.entries(), view.items);
  // FRAME MB-01b R4b r1: the confirmed field repairs and decisions (page 2's own derivation)
  const field_repairs = fieldRepairRowsFromWorkbench(view.fieldRepairs.entries());
  const field_repair_groups = fieldRepairGroupRowsFromWorkbench(view.fieldRepairGroups.entries(), view.fieldRepairs.entries());
  const wall_runs = wallRunRowsFromWorkbench(view.wallRuns.entries());   // FRAME MB-01b R5a r1 (page 2's own derivation)
  const application_methods = applicationMethodRowsFromWorkbench(view.appMethods.entries());   // FRAME MB-01b Q4-EDGE r1
  const edge_assemblies = edgeAssemblyRowsFromWorkbench(view.edgeAssemblies.entries());        // FRAME MB-01b Q4-EDGE r1
  const valley_assemblies = valleyAssemblyRowsFromWorkbench(view.valleyAssemblies.entries());  // FRAME MB-01b Q2-VALLEY r1
  const layer_stacks = layerStackRowsFromWorkbench(view.layerStacks.entries());                // FRAME MB-01b Q5-LAYERS r1
  return {
    valley_intersections: valley_intersections.filter((r) => !replacedIds.has(String(r.face_id))),
    notches: notches.filter((n) => !(n.member_face_ids || []).some((m) => replacedIds.has(String(m)))),
    appurtenances, user_appurtenance_repairs, replaced_facets, appurtenance_components, chimney_top_components,
    repair_patch_clusters, field_repairs, field_repair_groups, wall_runs, application_methods, edge_assemblies,
    valley_assemblies,                                                                         // FRAME MB-01b Q2-VALLEY r1
    layer_stacks                                                                               // FRAME MB-01b Q5-LAYERS r1
  };
}

// ------------------------------------------------------------------------------------------ the transaction
export const CLAIM_TXN_KEY = 'claimLoadTxn';                 // the commit marker
const TXN_STAGE = CLAIM_TXN_KEY + '.';                       // staged values: woodShakeWorkbench.claimLoadTxn.<key>
const TXN_KEYS = CLAIM_SESSION_KEYS.concat(['loadNotice', SESSION_STAMP_KEY]);  // every key a load owns

export class ClaimSettlePending extends ClaimCodecError {}

function clearStaging(storage) {
  for (const k of TXN_KEYS) {
    try { storage.removeItem(CLAIM_PREFIX + TXN_STAGE + k); } catch (_e) { /* inactive without the marker */ }
  }
}

function unchanged(e) {
  return new ClaimCodecError('The claim could not be written to this browser session (' + (e && e.message ? e.message : e)
    + '). Free some browser storage (close other tabs of this tool, or clear this site’s data) and load the file '
    + 'again. Your current claim is unchanged.');
}

// Load a VALIDATED claim. Throws ClaimCodecError (nothing changed) or ClaimSettlePending (committed — the file's claim
// is now the active claim — but not yet settled; every page will finish it before reading).
export function applyClaimToSession(storage, obj) {
  const writes = sessionWritesFor(obj);
  writes[SESSION_STAMP_KEY] = newSessionStamp('load');                                 // FRAME IMPFIX3
  // An earlier load that committed but never settled IS the active claim: finish it before replacing it.
  if (storage.getItem(CLAIM_PREFIX + CLAIM_TXN_KEY) !== null) settleClaimLoad(storage);
  clearStaging(storage);                                     // leftovers of an earlier, failed staging
  try {                                                      // STAGE — no claim key is touched
    for (const [k, v] of Object.entries(writes)) storage.setItem(CLAIM_PREFIX + TXN_STAGE + k, v);
  } catch (e) {
    clearStaging(storage);
    throw unchanged(e);
  }
  try {                                                      // COMMIT — one setItem; it either happens or it does not
    storage.setItem(CLAIM_PREFIX + CLAIM_TXN_KEY, JSON.stringify({ v: 1, keys: Object.keys(writes) }));
  } catch (e) {
    clearStaging(storage);
    throw unchanged(e);
  }
  settleClaimLoad(storage);                                  // SETTLE — may leave the load pending, never half-read
}

// Finish a committed load: the staged values replace the claim keys. Idempotent; safe to retry after any failure.
// -> true when it settled a load, false when none was pending. Throws ClaimSettlePending when it cannot finish.
export function settleClaimLoad(storage) {
  const raw = storage.getItem(CLAIM_PREFIX + CLAIM_TXN_KEY);
  if (raw === null) return false;
  let marker = null;
  try { marker = JSON.parse(raw); } catch (_e) { marker = null; }
  if (!isObj(marker) || marker.v !== 1 || !Array.isArray(marker.keys) || marker.keys.some((k) => !TXN_KEYS.includes(k))) {
    throw new ClaimSettlePending('A claim load in this browser tab was interrupted and its record is unreadable, so '
      + 'nothing can be shown safely. Close this tab, open the tool in a new tab and load the claim file again.');
  }
  const staged = {};
  for (const k of marker.keys) {
    const v = storage.getItem(CLAIM_PREFIX + TXN_STAGE + k);
    if (v === null) {
      throw new ClaimSettlePending('A claim load in this browser tab was interrupted and is incomplete, so nothing can '
        + 'be shown safely. Close this tab, open the tool in a new tab and load the claim file again.');
    }
    staged[k] = v;
  }
  try {
    for (const k of TXN_KEYS) storage.removeItem(CLAIM_PREFIX + k);   // superseded at the commit; frees space first
    for (const k of marker.keys) storage.setItem(CLAIM_PREFIX + k, staged[k]);
  } catch (e) {
    throw new ClaimSettlePending('The claim file was accepted, but this browser could not finish storing it ('
      + (e && e.message ? e.message : e) + '). Nothing is shown until it can. Free some browser storage and reload '
      + 'this page — the load then finishes by itself.');
  }
  clearStaging(storage);
  storage.removeItem(CLAIM_PREFIX + CLAIM_TXN_KEY);
  return true;
}

// ================================================================= FRAME IMPFIX4 — START NEW CLAIM (Owner decision 5)
// THE one reset, used by the Start new claim button of every page. It clears the claim open in this browser tab: every session key
// this app owns, and page 2's distance acknowledgements. localStorage (logo, "Prepared by", page-4 mode), saved claim files and any
// other key are not touched.
const LINK_ACK_SESSION_KEY = 'frameAp01b.linkDistanceAcks';      // pages 2 and 4 name it; it belongs to one claim
const newSessionStamp = (why) => why + '-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2);

// Throws when anything is left. The new stamp goes first, so even an unfinished reset leaves every kept page out of date.
export function clearClaimSession(storage) {
  const stampKey = CLAIM_PREFIX + SESSION_STAMP_KEY, stamp = newSessionStamp('new'), marker = CLAIM_PREFIX + CLAIM_TXN_KEY;
  const setStamp = () => {
    try { storage.setItem(stampKey, stamp); } catch (_e) { /* full: tried again once the claim is gone */ }
    return storage.getItem(stampKey) === stamp;
  };
  const claimKeys = () => {
    const out = [];
    for (let i = 0; i < storage.length; i++) {
      const k = storage.key(i);
      if (k && k !== stampKey && (k.startsWith(CLAIM_PREFIX) || k === LINK_ACK_SESSION_KEY)) out.push(k);
    }
    return out.sort((a, b) => Number(b === marker) - Number(a === marker));      // a pending load's marker first: it can never finish later
  };
  const stamped = setStamp();
  claimKeys().forEach((k) => storage.removeItem(k));
  if (!stamped && !setStamp()) storage.removeItem(stampKey);
  if (claimKeys().length) throw new Error('part of the claim is still stored');
}

let newClaimStarted = false;
// inUse: is there anything to lose? close(): the page stops itself, so nothing on it can write after the claim is cleared.
// -> 'cancelled' (nothing changed) | 'started' (cleared; page 1 opens in place of this page) | 'failed' (said on screen)
// FRAME ANDINT2 (F3): `toKeep` = how the open claim can be kept, where Save claim on the report page is not the way.
export const KEEP_ON_REPORT_PAGE = 'To keep it, press Cancel and use Save claim on the report page. A claim can be saved there once its scope is confirmed. A '
  + 'claim file keeps photo names and captions, not the images.';
export function startNewClaim(win, { inUse = true, close = null, toKeep = KEEP_ON_REPORT_PAGE } = {}) {
  if (newClaimStarted) return 'started';                   // a second press while page 1 is opening
  if (inUse && !win.confirm('Start a new claim?\n\n'
      + 'This clears the claim open in this browser tab, with its scope, carrier lines, photos and report. The tool cannot tell whether '
      + 'you have saved it.\n\n'
      + toKeep + '\n\n'
      + 'Saved claim files, your logo and your settings are not cleared.')) return 'cancelled';
  newClaimStarted = true;
  try {
    if (close) close();
    clearClaimSession(win.sessionStorage);
  } catch (e) {
    newClaimStarted = false;
    const box = win.document.createElement('div');
    box.setAttribute('role', 'alert');
    box.setAttribute('data-new-claim-failed', '');
    box.style.cssText = 'position:fixed;inset:0;z-index:100000;background:#fff;color:#7a1b1b;padding:32px;font:16px system-ui,sans-serif;';
    const text = win.document.createElement('p');
    text.textContent = 'The claim could not be cleared completely (' + (e && e.message ? e.message : e) + '). Try again, or close this tab '
      + 'and open the tool in a new tab to start the next claim. Saved claim files were not changed.';
    const again = win.document.createElement('button');
    again.type = 'button'; again.textContent = 'Try again';
    again.addEventListener('click', () => { box.remove(); startNewClaim(win, { inUse: false, close }); });
    box.append(text, again);
    (win.document.body || win.document.documentElement).appendChild(box);
    return 'failed';
  }
  win.location.replace('./index.html');
  return 'started';
}

// Every page calls this (through a dynamic import, only when the marker exists) BEFORE reading any claim key. If the
// pending load cannot be finished it shows why and throws, so the page's own code never runs on a half-written claim.
export function settleOrStop(storage, doc) {
  try { return settleClaimLoad(storage); }
  catch (e) {
    try {
      const box = doc.createElement('div');
      box.setAttribute('role', 'alert');
      box.setAttribute('data-claim-load-pending', '');
      box.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#fff;color:#7a1b1b;padding:32px;font:16px system-ui,sans-serif;';
      box.textContent = e && e.message ? e.message : String(e);
      (doc.body || doc.documentElement).appendChild(box);
    } catch (_e) { /* the throw below still stops the page */ }
    throw e;
  }
}
