"""Select a fixture-scoped Element diagnostic source profile."""
PRESET_CASE = 'm5-polyphoneme-linux-element-hinge-hocket-preset'
SPECS = {'editor': 'editor_trace_spec.json', 'preset-cache': 'preset_cache_trace_spec.json'}


def profile_for(host, case_id, platform):
    if case_id == PRESET_CASE:
        if host != 'element' or platform != 'linux-x86_64':
            raise ValueError('preset-cache profile requires the exact Linux Element fixture')
        return 'preset-cache'
    if host == 'element' and platform in ('linux-x86_64', 'windows-x64'):
        return 'editor'
    if host == 'bespoke' and platform in ('linux-x86_64', 'windows-x64'):
        return 'none'
    raise ValueError('unsupported host/platform for diagnostic profile')


def require_profile(receipt, profile, spec_sha256=None):
    if receipt.get('element_trace_profile') != profile:
        raise ValueError('host diagnostic profile differs from requested fixture')
    if profile in SPECS:
        if not spec_sha256 or (receipt.get('editor_trace_source') or {}).get('spec_sha256') != spec_sha256:
            raise ValueError('host diagnostic source spec differs from requested fixture')
