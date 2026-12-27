"""Public API and direct CLI checks."""
import json
import subprocess
import sys
import numpy as np
import pytest
from phybora import FAMILIES, FAMILY_LABELS, PROJECT_NAME, PROJECT_SUITE, make_placed_instance


def test_public_names():
    assert len(FAMILIES)==len(FAMILY_LABELS)==5
    assert FAMILY_LABELS['morse_multiwell']=='Sextic multiwell'


def test_cli_json():
    p=subprocess.run([sys.executable,'-m','phybora','--family','elastic_network',
     '--dimension','2','--pattern','identity'],capture_output=True,text=True,check=True)
    o=json.loads(p.stdout)
    assert o['family']=='elastic_network' and o['dimension']==2
    assert abs(o['minimum_value'])<1e-12 and len(o['manifest_sha256'])==64
    assert o['generator']=='PHYBORA' and o['suite']==PROJECT_SUITE
    assert len(o['archived_instance_sha256'])==64


def test_parameter_rejection():
    with pytest.raises(ValueError):
        make_placed_instance('elastic_network',2,2,3,controls={'stiffness_scale':0.001})
    with pytest.raises(ValueError):
        make_placed_instance('not_a_family',2,2,3)
