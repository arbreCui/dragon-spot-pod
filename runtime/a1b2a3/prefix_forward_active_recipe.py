"""Pure build recipe for the active-loop candidate; no execution authority."""
import prefix_forward_active_build as s
import prefix_forward_recipe_v2 as old

SCHEMA = 'SPOT_PREFIX_FORWARD_ACTIVE_RECIPE_V1'
STATUS = 'PASS_SOURCE_RECIPE_ONLY_NOT_ADMITTED'
ON = s.ACTIVE_MODE
TOOLS = old.TOOLS
canonical = old.canonical
closure_jobs = old.closure_jobs
need = s.need


def topology(manifest, changed, mode):
    """Adapt protocol metadata only; parse and verify actual candidate bytes."""
    s.mode(mode)
    need(type(manifest) is dict and type(changed) is dict,
         'candidate manifest and changed-source mapping required')
    need('prefix_forward_derivation' not in manifest,
         'historical and active derivation fields cannot coexist')
    active = manifest.get('prefix_forward_active_derivation', {})
    need(type(active) is dict and active.get('schema') == s.SCHEMA and
         active.get('protocol') == s.protocol(mode) and
         active.get('qualification') == s.QUALIFICATION,
         'exact active candidate protocol and qualification required')
    parent_mode = s.PARENT_MODES[mode]
    parent = manifest.get('historical_parent_prefix_forward_derivation', {})
    need(type(parent) is dict and parent.get('protocol') == old.s.protocol(parent_mode),
         'historical parent protocol differs')
    # This view is only the dependency parser's input, never a build identity.
    view = dict(sources=manifest['sources'],
                dragon_link_order=manifest['dragon_link_order'],
                prefix_forward_derivation=dict(protocol=parent['protocol']))
    return old.topology(view, changed, parent_mode)


def plan(tools, build, python, mode='disabled'):
    """Describe the complete jobs without exporting, compiling or admitting."""
    build = old.context(tools, build, python)
    s.mode(mode)
    manifest, changed, _ = s.source_plan(mode)
    graph = topology(manifest, changed, mode)
    order = [str(build/'source'/name) for name in graph['overlay_order']]
    jobs = old.j
    metadata = jobs.metadata_jobs(tools, build)
    compilation = jobs.compilation_jobs(manifest, tools, build, order, python)
    need(len(metadata) == 9 and len(compilation) == 80, 'complete recipe count')
    steps = [dict(runtime=name,
                  dependency_job=jobs.dependency_job(tools, build, index),
                  conditional_rebind=[0, 1],
                  after_rebind=closure_jobs(tools, build, index,
                                           str(build/'runtime'/name)+':\n'))
             for index, name in enumerate(jobs.RUNTIME_ORDER)]
    return dict(schema=SCHEMA, status=STATUS, mode=mode,
        execution_admitted=False, compilation_executed=False,
        transport_started=False, resource_admitted=False,
        identity_binding_created=False,
        source_manifest_sha256=s.sha_bytes(canonical(manifest)),
        source_summary=manifest['summary'], protocol=s.protocol(mode),
        topology=graph, gc_policy=dict(jobs.GC_POLICY),
        metadata_jobs=metadata, compilation_jobs=compilation,
        runtime_steps=steps,
        command_counts=dict(metadata=9, compilation_link_locate=80,
            dependency_inspection=7, signing_verification=14,
            conditional_rebinding=[0, 7], complete_range=[110, 117],
            actual_executed=0),
        limits=dict(s.LIMITS, complete_process_tree=True, compiler_jobs=1),
        clock='shared 300s')
