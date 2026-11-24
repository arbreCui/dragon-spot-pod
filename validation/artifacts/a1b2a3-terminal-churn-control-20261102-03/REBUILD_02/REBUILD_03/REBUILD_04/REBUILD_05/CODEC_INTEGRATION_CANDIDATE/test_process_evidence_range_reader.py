"""Pure structural tests for draft range reader; callbacks are explicit fixtures.

These tests are not native qualification. Production must bind the unchanged
independent native semantic callbacks and actual immutable file identity loader.
"""
import base64
import copy
import hashlib
import json
import unittest
from unittest import mock
import zlib

import process_evidence_range_reader as r


def five():
    return {key:[] for key in r.STREAMS}


def event_sample():
    value = five()
    value['exit_boundary_evidence'] = [dict(seq=1,batch=1,pid=102,
        decision='CONFIRMED_GONE',kill0=[dict(state='ABSENT',errno=3)],
        started_monotonic=2.0,finished_monotonic=2.01,
        partial_observed=dict(rss_bytes=2048,identities={'100':dict(identity=[100,501,501,111,222])}),fixture=True)]
    value['repair_records'] = [dict(event_seq=1,batch=1,pid=102,restart_from='first_closure')]
    return value


def block(sample,index=3):
    data = r.canonical(sample)
    return dict(sample_index=index,raw_size=len(data),raw_sha256=hashlib.sha256(data).hexdigest(),
                zlib_base64=base64.b64encode(zlib.compress(data,6)).decode())


def span(first,samples,blocks):
    counts = dict.fromkeys(r.STREAMS,0)
    chain = r.CHAIN_SEED
    size = 0
    for row in blocks:
        sample = json.loads(zlib.decompress(base64.b64decode(row['zlib_base64'])))
        size += row['raw_size']
        for key in counts:
            counts[key] += len(sample[key])
        frame = r.canonical({k:row[k] for k in ('sample_index','raw_size','raw_sha256')})
        chain = hashlib.sha256(bytes.fromhex(chain)+frame).hexdigest()
    return dict(schema=r.SPAN_SCHEMA,first_sample=first,samples=samples,block_count=len(blocks),
                stream_counts=counts,decoded_bytes=size,chain_sha256=chain)


def peak(pid,rss,sample):
    rows = [[100,1,100,1]] if pid is None else [[100,1,100,1],[pid,100,pid,1]]
    return dict(owner_pid=100,direct_pid=pid,rows=rows,charged_rss_rows=copy.deepcopy(rows),rss_bytes=rss,
                observed_identities={'100':dict(uid=501,ruid=501)},
                **copy.deepcopy(sample))


def summary(first,samples,start,end,*,initial=False,empty=False):
    value = dict.fromkeys(r.SUMMARY_KEYS)
    value.update(pending_protocol=r.PENDING_PROTOCOL,samples=samples,
        maximum_finish_to_next_start_seconds=0. if initial or empty else .97,
        total_observer_seconds=.01 if initial else 0. if empty else .06,
        maximum_observer_seconds=.01 if initial else 0. if empty else .03,
        backend_counters=dict.fromkeys(r.COUNTERS,0),retries=0,
        maximum_current_pids=1 if initial else 0 if empty else 2,
        maximum_charged_pids=1 if initial else 0 if empty else 2,
        peak_rss_bytes=1024 if initial else 0 if empty else 2048,
        interval_started_monotonic=start,interval_finished_monotonic=end,all_samples_retained=False)
    value['backend_counters'].update(list_calls=samples,task_calls=3*samples,batches=samples)
    for key in r.FLOAT_COUNTERS:
        value['backend_counters'][key]=0.
    if empty:
        value['boundary_span']=span(first,0,[])
    else:
        value.update(first_started_monotonic=.01 if initial else 1.1,
            last_finished_monotonic=.02 if initial else 3.,
            peak_started_monotonic=.01 if initial else 1.99,
            peak_finished_monotonic=.02 if initial else 2.02,
            peak_sample_index=1 if initial else 3,
            peak_snapshot=peak(None,1024,five()) if initial else peak(101,2048,event_sample()))
        value['first_sample_delay_seconds']=value['first_started_monotonic']-start
        value['last_sample_to_close_seconds']=end-value['last_finished_monotonic']
        blocks=[] if initial else [block(event_sample())]
        value['boundary_span']=span(first,samples,blocks)
        if not initial:
            value['backend_counters'].update(kill0_checks=1,confirmed_exit_repairs=1,exit_boundary_events=1)
    return value


def report():
    initial=summary(1,1,0.,.5,initial=True)
    job=summary(2,3,1.,4.)
    empty=summary(5,0,5.,5.1,empty=True)
    global_value=copy.deepcopy(job)
    global_value.update(samples=4,interval_started_monotonic=0.,interval_finished_monotonic=6.,
        first_started_monotonic=.01,first_sample_delay_seconds=.01,last_sample_to_close_seconds=3.,
        maximum_finish_to_next_start_seconds=1.08,total_observer_seconds=.07,
        boundary_span=span(1,4,[block(event_sample())]))
    global_value['backend_counters']={k:initial['backend_counters'][k]+job['backend_counters'][k] for k in r.COUNTERS}
    ledger=dict(schema=r.SCHEMA,policy_id=r.POLICY_ID,samples=4,
                stream_counts=span(1,4,[block(event_sample())])['stream_counts'],blocks=[block(event_sample())])
    return dict(observation_storage=r.STORAGE,owner_pid=100,owner_started=0.,finished_monotonic=6.,
        environment=dict(uid=501,euid=501),
        observation_ledger=ledger,process_observation=global_value,initial_process_observation=initial,
        commands=[dict(label='compiler',pid=101,owner_pid=100,owner_started=0.,start_monotonic=1.,end_monotonic=4.,
                       process_observation=job)],
        workers=[dict(label='fast',pid=103,owner_pid=100,owner_started=0.,start_monotonic=5.,end_monotonic=5.1,
                      process_observation=empty)],
        timeline=[dict(kind='command',label='compiler'),dict(kind='worker',label='fast')],
        sampled_tree_peak_bytes=2048,sampled_peak_process_rows=copy.deepcopy(job['peak_snapshot']['charged_rss_rows']))


def sample_validator(sample,index,scope):
    # Only this deliberately tiny fixture protocol; not a native validator.
    if sample != event_sample() or index != 3 or scope['direct_pid'] != 101:
        raise r.Refusal('fixture native boundary rejected')


def peak_validator(value,*,owner_pid,direct_pid):
    if value['owner_pid'] != owner_pid or value['direct_pid'] != direct_pid:
        raise r.Refusal('fixture owner')
    size = sum(row[3]*1024 for row in value['charged_rss_rows'])
    if size != value['rss_bytes']:
        raise r.Refusal('fixture conservative RSS')
    return dict(rss_bytes=size)


def validate(value,**kwargs):
    return r.validate_report(value,check=lambda:None,validate_sample=sample_validator,
                             validate_peak=peak_validator,**kwargs)


def pinned(path,value):
    raw=r.canonical(value)
    return raw,dict(path=path,size_bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                   identity=[1,2,33188,1,len(raw),10,10])


def manifested(value=None):
    value=report() if value is None else copy.deepcopy(value)
    ledger=value.pop('observation_ledger')
    binding=dict(owner_pid=100,owner_started=0.,launch_sha256='a'*64)
    saved={}
    entries=[]
    # Event-free initial segment and event-bearing serial segment.
    for i,first,last,blocks in ((1,1,1,[]),(2,2,4,ledger['blocks'])):
        segment=dict(schema=r.SEGMENT_SCHEMA,policy_id=r.POLICY_ID,owner_binding=binding,
                     sequence=i,first_sample=first,last_sample=last,blocks=blocks)
        raw,pin=pinned('/owned/segment-'+str(i)+'.json',segment)
        saved[pin['path']]=raw
        entries.append(dict(pin=pin,sequence=i,first_sample=first,last_sample=last,block_count=len(blocks),
            encoded_block_bytes=sum(len(r.canonical(b)) for b in blocks),decoded_bytes=sum(b['raw_size'] for b in blocks)))
    manifest=dict(schema=r.MANIFEST_SCHEMA,policy_id=r.POLICY_ID,owner_binding=binding,
                  ledger_header={k:v for k,v in ledger.items() if k!='blocks'},segments=entries)
    raw,pin=pinned('/owned/manifest.json',manifest)
    saved[pin['path']]=raw
    value['observation_manifest_pin']=pin
    return value,manifest,saved,binding


class RangeTests(unittest.TestCase):
    def test_eventless_peak_and_trailing_empty_samples_need_no_fabricated_block(self):
        value=report();value['observation_ledger']['blocks']=[]
        value['observation_ledger']['stream_counts']=dict.fromkeys(r.STREAMS,0)
        for summary in (value['process_observation'],value['commands'][0]['process_observation']):
            s=summary['boundary_span'];summary['boundary_span']=span(s['first_sample'],s['samples'],[])
            summary['peak_snapshot'].update(five())
            for key in r.DERIVED:summary['backend_counters'][key]=0. if key in r.FLOAT_COUNTERS else 0
        def forbidden(*args):raise AssertionError('there was no boundary event')
        result=r.validate_report(value,check=lambda:None,validate_sample=forbidden,validate_peak=peak_validator)
        self.assertEqual(result['blocks'],0)
        self.assertEqual(result['samples'],4)

    def test_current_host_identity_cannot_be_changed_around_frozen_facts(self):
        for field in ('uid','euid'):
            value=report();value['environment'][field]=502
            with self.subTest(field=field),self.assertRaises(r.Refusal):validate(value)

    def test_exact_streaming_range_and_hash_roles(self):
        value=report();before=r.canonical(value)
        result=validate(value)
        self.assertEqual(result['blocks'],1)
        self.assertEqual(result['scope_count'],3)
        self.assertEqual(result['samples'],4)
        self.assertEqual(result['canonical_encoded_ledger']['sha256'],hashlib.sha256(r.canonical(value['observation_ledger'])).hexdigest())
        self.assertFalse(result['native_authentication_granted'])
        self.assertFalse(result['execution_admitted'])
        self.assertFalse(result['original_file_identity_verified'])
        self.assertEqual(r.canonical(value),before)

    def test_old_policy_schema_and_raw_lists_are_not_implicitly_upgraded(self):
        for mode in ('old_schema','old_policy','old_span','storage','raw_lists'):
            value=report()
            if mode=='old_schema':value['observation_ledger']['schema']='SPOT_BOUNDARY_SAMPLE_CODEC_CANDIDATE_V1'
            elif mode=='old_policy':value['observation_ledger']['policy_id']='V1'
            elif mode=='old_span':value['process_observation']['boundary_span']['schema']='V1'
            elif mode=='storage':del value['observation_storage']
            else:value['process_observation']['exit_boundary_evidence']=[]
            with self.subTest(mode=mode),self.assertRaises(r.Refusal):validate(value)

    def test_missing_overlap_gap_or_swap_of_scope_rejected(self):
        for mode in ('first','empty','total','swap','duplicate','foreign','overlap'):
            value=report()
            if mode=='first':value['commands'][0]['process_observation']['boundary_span']['first_sample']=1
            elif mode=='empty':value['workers'][0]['process_observation']['boundary_span']['first_sample']=4
            elif mode=='total':value['observation_ledger']['samples']=5
            elif mode=='swap':value['timeline'].reverse()
            elif mode=='duplicate':value['timeline'][1]=dict(value['timeline'][0])
            elif mode=='foreign':value['timeline'][1]['label']='foreign'
            else:value['workers'][0]['start_monotonic']=3.
            with self.subTest(mode=mode),self.assertRaises(r.Refusal):validate(value)

    def test_range_hash_count_and_decoded_bytes_are_independent(self):
        for who in ('process_observation','initial_process_observation','job'):
            for key in ('chain_sha256','decoded_bytes','block_count','stream_counts'):
                value=report()
                s=value['commands'][0]['process_observation'] if who=='job' else value[who]
                if key=='chain_sha256':s['boundary_span'][key]='0'*64
                elif key=='stream_counts':s['boundary_span'][key]['pending_rechecks']+=1
                else:s['boundary_span'][key]+=1
                with self.subTest(who=who,key=key),self.assertRaises(r.Refusal):validate(value)

    def test_every_event_block_uses_the_required_native_validator(self):
        calls=[]
        def cb(sample,index,scope):
            calls.append((index,scope['label']))
            sample_validator(sample,index,scope)
        r.validate_report(report(),check=lambda:None,validate_sample=cb,validate_peak=peak_validator)
        self.assertEqual(calls,[(3,'compiler')])
        def refuse(*args):raise r.Refusal('native refusal is never codec success')
        with self.assertRaisesRegex(r.Refusal,'native refusal'):
            r.validate_report(report(),check=lambda:None,validate_sample=refuse,validate_peak=peak_validator)

    def test_native_callback_cannot_rewrite_canonical_facts(self):
        def changed(sample,index,scope):sample['repair_records'].clear()
        with self.assertRaisesRegex(r.Refusal,'cannot rewrite'):
            r.validate_report(report(),check=lambda:None,validate_sample=changed,validate_peak=peak_validator)

    def test_global_metrics_cannot_hide_changed_scope_metrics(self):
        for key in sorted(r.COUNTERS):
            value=report();value['process_observation']['backend_counters'][key]+=1
            with self.subTest(key=key),self.assertRaises(r.Refusal):validate(value)

    def test_event_counters_checked_even_when_global_and_job_changed_together(self):
        for key in sorted(r.DERIVED):
            value=report()
            for s in (value['process_observation'],value['commands'][0]['process_observation']):
                s['backend_counters'][key]+=1
            with self.subTest(key=key),self.assertRaises(r.Refusal):validate(value)

    def test_peak_index_content_time_and_rss_cannot_drift(self):
        for mode in ('index','content','time','rss','rows','global_scope'):
            value=report();s=value['commands'][0]['process_observation']
            if mode=='index':s['peak_sample_index']=2
            elif mode=='content':s['peak_snapshot']['repair_records']=[]
            elif mode=='time':s['peak_started_monotonic']=2.005
            elif mode=='rss':s['peak_rss_bytes']=r.MAX_RSS
            elif mode=='rows':value['sampled_peak_process_rows']=[]
            else:value['process_observation']['peak_sample_index']=2
            with self.subTest(mode=mode),self.assertRaises(r.Refusal):validate(value)

    def test_global_and_job_elapsed_coverage_cannot_be_relabelled(self):
        for key in ('maximum_finish_to_next_start_seconds','total_observer_seconds','maximum_observer_seconds'):
            value=report();value['process_observation'][key]+=.1
            with self.subTest(key=key),self.assertRaises(r.Refusal):validate(value)

    def test_whole_report_stays_unchanged_when_deadline_interrupts_readback(self):
        value=report();before=r.canonical(value);calls=[]
        def stop():
            calls.append(1)
            if len(calls)==4:raise TimeoutError('original deadline')
        with self.assertRaises(TimeoutError):
            r.validate_report(value,check=stop,validate_sample=sample_validator,validate_peak=peak_validator)
        self.assertEqual(before,r.canonical(value))


class DecoderTests(unittest.TestCase):
    def test_corruption_truncation_and_concatenation_rejected(self):
        for mode in ('hash','size','truncate','tail','concat','base64'):
            value=report();b=value['observation_ledger']['blocks'][0]
            packed=base64.b64decode(b['zlib_base64'])
            if mode=='hash':b['raw_sha256']='0'*64
            elif mode=='size':b['raw_size']+=1
            elif mode=='base64':b['zlib_base64']+='\n'
            else:
                packed=packed[:-1] if mode=='truncate' else packed+(b'x' if mode=='tail' else zlib.compress(b'{}'))
                b['zlib_base64']=base64.b64encode(packed).decode()
            with self.subTest(mode=mode),self.assertRaises(r.Refusal):validate(value)

    def test_decompression_bomb_actual_length_checked(self):
        value=report();b=value['observation_ledger']['blocks'][0]
        huge=b'x'*(r.MAX_BLOCK_BYTES+1)
        b.update(raw_size=1,raw_sha256=hashlib.sha256(huge).hexdigest(),zlib_base64=base64.b64encode(zlib.compress(huge)).decode())
        with self.assertRaisesRegex(r.Refusal,'bounded zlib'):validate(value)

    def test_outer_original_bytes_and_duplicate_keys_are_bounded(self):
        with self.assertRaises(r.Refusal):r.decode_json_bytes(b' '* (r.MAX_REPORT_BYTES+1))
        with self.assertRaises(r.Refusal):r.decode_json_bytes(b'{"a":1,"a":2}')
        with self.assertRaises(r.Refusal):r.decode_json_bytes(b'{"a":NaN}')

    def test_per_stream_cumulative_and_header_caps_rejected_before_native(self):
        value=report();value['observation_ledger']['stream_counts']['pending_rechecks']=4097
        with self.assertRaises(r.Refusal):validate(value)
        with mock.patch.object(r,'MAX_DECODED_BYTES',1):
            with self.assertRaises(r.Refusal):validate(report())
        with mock.patch.object(r,'MAX_LEDGER_BYTES',256):
            with self.assertRaises(r.Refusal):validate(report())


class ManifestTests(unittest.TestCase):
    def test_segmented_and_inmemory_global_wire_hash_are_identical(self):
        original=validate(report())
        value,manifest,saved,binding=manifested();loads=[]
        def load(pin):loads.append(pin['path']);return saved[pin['path']]
        result=validate(value,manifest=manifest,load=load,expected_owner_binding=binding)
        self.assertEqual(result['canonical_encoded_ledger'],original['canonical_encoded_ledger'])
        self.assertEqual(result['original_facts_chain_sha256'],original['original_facts_chain_sha256'])
        self.assertEqual(loads,['/owned/manifest.json','/owned/segment-1.json','/owned/segment-2.json'])
        self.assertEqual(result['storage']['segment_original_bytes'],sum(len(v) for k,v in saved.items() if 'segment-' in k))

    def test_original_file_sha_not_decoded_or_semantic_sha(self):
        value,manifest,saved,binding=manifested()
        def changed(pin):return saved[pin['path']]+b'\n'
        with self.assertRaisesRegex(r.Refusal,'stored bytes'):
            validate(value,manifest=manifest,load=changed,expected_owner_binding=binding)

    def test_manifest_wrong_owner_launch_sequence_range_or_declared_bytes(self):
        for mode in ('pid','launch','sequence','gap','duplicate','count','encoded','decoded','schema'):
            value,manifest,saved,binding=manifested()
            if mode=='pid':manifest['owner_binding']['owner_pid']=999
            elif mode=='launch':manifest['owner_binding']['launch_sha256']='b'*64
            elif mode=='schema':manifest['schema']='old'
            elif mode=='sequence':manifest['segments'][1]['sequence']=3
            elif mode=='gap':manifest['segments'][1]['first_sample']=3
            elif mode=='duplicate':manifest['segments'][1]['pin']=manifest['segments'][0]['pin']
            elif mode=='count':manifest['segments'][1]['block_count']+=1
            elif mode=='encoded':manifest['segments'][1]['encoded_block_bytes']+=1
            else:manifest['segments'][1]['decoded_bytes']+=1
            raw,pin=pinned('/owned/manifest.json',manifest);saved[pin['path']]=raw;value['observation_manifest_pin']=pin
            with self.subTest(mode=mode),self.assertRaises(r.Refusal):
                validate(value,manifest=manifest,load=lambda p:saved[p['path']],expected_owner_binding=dict(owner_pid=100,owner_started=0.,launch_sha256='a'*64))

    def test_segment_owner_cannot_change_even_with_new_content_hash(self):
        value,manifest,saved,binding=manifested()
        path='/owned/segment-2.json';segment=json.loads(saved[path]);segment['owner_binding']['launch_sha256']='b'*64
        raw,pin=pinned(path,segment);saved[path]=raw;manifest['segments'][1]['pin']=pin
        raw,pin=pinned('/owned/manifest.json',manifest);saved[pin['path']]=raw;value['observation_manifest_pin']=pin
        with self.assertRaises(r.Refusal):validate(value,manifest=manifest,load=lambda p:saved[p['path']],expected_owner_binding=binding)

    def test_mixed_embedded_and_manifest_storage_is_rejected(self):
        value,manifest,saved,binding=manifested()
        value['observation_ledger']=report()['observation_ledger']
        with self.assertRaises(r.Refusal):validate(value,manifest=manifest,load=lambda p:saved[p['path']],expected_owner_binding=binding)

    def test_loader_refusal_is_not_replaced_by_a_local_reconstructed_report(self):
        value,manifest,saved,binding=manifested()
        def denied(pin):raise PermissionError('original identity/namespace mismatch')
        with self.assertRaises(PermissionError):validate(value,manifest=manifest,load=denied,expected_owner_binding=binding)

    def test_worker_command_prefix_allows_initial_and_worker_gaps_without_claiming_full_coverage(self):
        value,manifest,saved,binding=manifested()
        spans=[value['commands'][0]['process_observation']['boundary_span']]
        result=r.validate_manifest_ranges(value['observation_manifest_pin'],spans,
            load=lambda p:saved[p['path']],expected_owner_binding=binding,check=lambda:None)
        self.assertTrue(result['partial_scope_coverage'])
        self.assertFalse(result['native_semantics_qualified'])
        self.assertFalse(result['full_host_qualification'])
        self.assertEqual(result['spans_verified'],1)

    def test_worker_prefix_rejects_modified_missing_duplicated_ranges(self):
        for mode in ('hash','bytes','overlap','end'):
            value,manifest,saved,binding=manifested()
            spans=[copy.deepcopy(value['commands'][0]['process_observation']['boundary_span'])]
            if mode=='hash':spans[0]['chain_sha256']='0'*64
            elif mode=='bytes':spans[0]['decoded_bytes']+=1
            elif mode=='overlap':spans.append(copy.deepcopy(spans[0]))
            else:spans[0]['samples']+=1
            with self.subTest(mode=mode),self.assertRaises(r.Refusal):
                r.validate_manifest_ranges(value['observation_manifest_pin'],spans,
                    load=lambda p:saved[p['path']],expected_owner_binding=binding,check=lambda:None)

    def test_empty_requested_command_prefix_still_verifies_all_pinned_segments(self):
        value,manifest,saved,binding=manifested();loads=[]
        def load(pin):loads.append(pin['path']);return saved[pin['path']]
        result=r.validate_manifest_ranges(value['observation_manifest_pin'],[],load=load,
            expected_owner_binding=binding,check=lambda:None)
        self.assertEqual(len(loads),3)
        self.assertEqual(result['spans_verified'],0)


if __name__ == '__main__':
    unittest.main()
