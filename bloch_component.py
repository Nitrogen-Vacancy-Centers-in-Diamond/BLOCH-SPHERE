"""Stable-key Plotly component that updates the sphere without remounting it."""
from pathlib import Path

import plotly
from streamlit.components.v1 import declare_component

ROOT = Path(__file__).resolve().parent
BUNDLE = declare_component("nv_plotly_assets", path=str(Path(plotly.__file__).parent / "package_data"))
DRAW = declare_component("nv_bloch_view", path=str(ROOT / "frontend"))


def draw(fig, key, revision, config, playing):
    DRAW(spec=fig.to_json(), bundle=BUNDLE.name, cameraKey=key, revision=revision,
         config=config, playing=playing, key=key)

