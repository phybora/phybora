"""Placed benchmark instances and deterministic representation manifests."""
from dataclasses import dataclass
import hashlib,json
import numpy as np
from .sources import NativeEnergy, make_native_energy
from .controls import make_controlled_energy
from .flows import TwistFlow
from .transport import deterministic_target, transport_between, make_placed_representation
from .identity import PROJECT_NAME, PROJECT_SUITE
from ._archive_compatibility import ARCHIVED_MANIFEST_SUITE

@dataclass(frozen=True)
class PlacedInstance:
    source:NativeEnergy
    transport:TwistFlow
    geometry:TwistFlow
    target:np.ndarray
    placement_seed:int

    @property
    def dimension(self):return self.source.dimension

    @property
    def optimum(self):return 0.0

    @property
    def minimizer(self):
        # W(x)=V(T^-1(Phi(x))) -> minimizer Phi^-1(T(source.xstar))
        return self.geometry(self.target,inverse=True)

    def __call__(self,x):
        return self.source(self.transport(self.geometry(x),inverse=True))

    def archived_manifest(self):
        """Exact historical manifest and SHA-256 for frozen Native v2.3 records."""
        data={'suite':ARCHIVED_MANIFEST_SUITE,
              'source':self.source.specification(),
              'placement_seed':str(self.placement_seed),
              'placement_target':self.target.tolist(),
              'transport':self.transport.specification(),
              'representation':self.geometry.specification(),
              'certified':['box-preserving smooth diffeomorphism',
                           'det(DPhi)=1 analytically',
                           'same uniform-fitness distribution within fixed source',
                           'same critical-point topology and critical values within fixed source'],
              'known_optimum':0.,
              'one_known_minimizer':self.minimizer.tolist(),
              'scope':'Morse/Landau critical-point counts apply only to interior nondegenerate strata.'}
        ser=json.dumps(data,sort_keys=True,separators=(',',':'))
        data['instance_sha256']=hashlib.sha256(ser.encode()).hexdigest()
        return data

    def manifest(self):
        """PHYBORA public manifest, with a link to the frozen archival identity.

        The public SHA-256 hashes these public fields. The archived fingerprint
        remains separately available for exact reconstruction of old studies.
        Neither identity changes the objective function or optimizer seeds.
        """
        archived=self.archived_manifest()
        public={k:v for k,v in archived.items() if k not in ('suite','instance_sha256')}
        public['generator']=PROJECT_NAME
        public['suite']=PROJECT_SUITE
        public['archived_instance_sha256']=archived['instance_sha256']
        ser=json.dumps(public,sort_keys=True,separators=(',',':'))
        public['instance_sha256']=hashlib.sha256(ser.encode()).hexdigest()
        return public


def make_placed_instance(family, dimension, instance_seed, placement_seed,
                         geometry_seed=0, pattern='identity', strength=1.,
                         mode='free',regime='mixed',controls=None,source_mode='spread'):
    source=make_controlled_energy(family,dimension,instance_seed,regime=regime,center_mode=source_mode,**(controls or {}))
    target=deterministic_target(dimension,placement_seed)
    # Reproducible minimizer transport, same for all representation conditions.
    transport=transport_between(source.xstar,target,placement_seed=placement_seed)
    geometry=make_placed_representation(dimension,geometry_seed,pattern,strength,
                                        target,mode=mode)
    return PlacedInstance(source,transport,geometry,target,int(placement_seed))
