"""Plotly views sharing one QuTiP trajectory and simulation cursor."""
import numpy as np
import plotly.graph_objects as go

BLUE, RED, GREEN, ORANGE, PURPLE, GRAY = "#4986f7", "#ff7187", "#32c66c", "#ffa935", "#c6a1ff", "#9aa8ba"
BACKGROUND = "#181818"
SPHERE_HEIGHT = 460
PLOT_CONFIG = {"displaylogo": False, "scrollZoom": True}


def layout(fig, height=270):
    fig.update_layout(template="plotly_dark", height=height, paper_bgcolor=BACKGROUND,
                      plot_bgcolor="#1e1e1e", margin=dict(l=52, r=16, t=20, b=45),
                      legend=dict(orientation="h"), hovermode="closest", uirevision="nv")
    return fig


def path(fig, xyz, name, color, width=3, dash="solid", legend=False):
    fig.add_scatter3d(x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2], mode="lines",
                      name=name, line=dict(color=color, width=width, dash=dash),
                      showlegend=legend, hoverinfo="skip")


def cone(fig, point, vector, color, size):
    fig.add_cone(x=[point[0]], y=[point[1]], z=[point[2]],
                 u=[vector[0]], v=[vector[1]], w=[vector[2]], anchor="tip",
                 sizemode="raw", sizeref=size, colorscale=[[0, color], [1, color]],
                 showscale=False, hoverinfo="skip")


def sphere(xyz, trace, stages, index, axis, options, camera_revision):
    elevation, azimuth = np.mgrid[0:np.pi:27j, 0:2*np.pi:49j]
    x = np.sin(elevation)*np.cos(azimuth)
    y = np.sin(elevation)*np.sin(azimuth)
    z = np.cos(elevation)
    fig = go.Figure(go.Surface(x=x, y=y, z=z, opacity=.13, showscale=False,
                               colorscale=[[0, "#69798e"], [1, "#879cb6"]], hoverinfo="skip"))
    angle = np.linspace(0, 2*np.pi, 100)
    for meridian in np.linspace(0, np.pi, 4, endpoint=False):
        path(fig, np.column_stack((np.sin(angle)*np.cos(meridian),
                                  np.sin(angle)*np.sin(meridian), np.cos(angle))),
             "Meridian", "#586473")
    for height in (-.5, 0., .5):
        radial = np.sqrt(1-height**2)
        path(fig, np.column_stack((radial*np.cos(angle), radial*np.sin(angle),
                                  np.full_like(angle, height))), "Latitude",
             GRAY if height == 0 else "#48515d", dash="dash" if height == 0 else "dot")
    radius = np.linspace(0, 1, 5)
    fig.add_surface(x=np.outer(radius, np.cos(angle)), y=np.outer(radius, np.sin(angle)),
                    z=np.zeros((len(radius), len(angle))), opacity=.07, showscale=False,
                    colorscale=[[0, GRAY], [1, GRAY]], hoverinfo="skip")
    for unit in np.eye(3):
        path(fig, np.array([-1.12*unit, 1.12*unit]), "Axis", "#7c8087")
    fig.add_scatter3d(x=[1.16, 0, 0, 0], y=[0, 1.16, 0, 0], z=[0, 0, 1.16, -1.16],
                      text=["X", "Y", "Z · |0⟩", "|1⟩"], mode="text",
                      textfont=dict(size=15, color="#f2f2f2"), showlegend=False, hoverinfo="skip")
    if options["trajectory"]:
        for j, stage in enumerate(stages):
            stage_indices = np.flatnonzero(trace.stage_ids == j)
            start = stage_indices[0]
            stop = min(stage_indices[-1]+2, len(xyz))
            color = BLUE if stage.driven else GRAY
            name = "Driven" if stage.driven else "Free"
            path(fig, xyz[start:stop], name, color, width=3, legend=True)
            traveled = xyz[start:min(stop, index+1)]
            if len(traveled) > 1:
                path(fig, traveled, "Traveled", color, width=8)
    if options["axis"] and axis is not None and np.linalg.norm(axis) > 0:
        direction = axis / np.linalg.norm(axis)
        path(fig, np.array([-direction, direction])*1.15, "Rotation axis",
             ORANGE, width=5, dash="dash", legend=True)
    for label, point, color in [("Initial", xyz[0], "#e5e9ee"), ("Final", xyz[-1], PURPLE)]:
        if not stages and label == "Final":
            continue
        fig.add_scatter3d(x=[point[0]], y=[point[1]], z=[point[2]], name=label,
                          mode="markers", marker=dict(size=4, color=color),
                          hovertemplate=label+"<extra></extra>")
    tip = xyz[index]
    path(fig, np.array([np.zeros(3), tip]), "Current state", GREEN, width=9)
    cone(fig, tip, tip, GREEN, .14)
    grid = dict(visible=False, range=[-1.22, 1.22])
    layout(fig, SPHERE_HEIGHT)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), legend=dict(x=.02, y=.015),
                      scene=dict(aspectmode="cube", uirevision=str(camera_revision),
                                 xaxis=grid, yaxis=grid, zaxis=grid,
                                 camera=dict(projection=dict(type="orthographic"),
                                             eye=dict(x=.90, y=.98, z=.40))))
    return fig


def stage_ranges(trace, stages):
    for i, stage in enumerate(stages):
        start = trace.starts[i]
        end = trace.starts[i+1] if i+1 < len(stages) else trace.times[-1]
        yield stage, start, end


def signals(trace, stages, curves, index, ylabel, y_range=None):
    fig = go.Figure()
    for name, values, color in curves:
        fig.add_scatter(x=trace.times, y=values, name=name, mode="lines", connectgaps=False,
                        line=dict(color=color, dash="dash" if name.endswith("analytical") else "solid"))
    for stage, start, end in stage_ranges(trace, stages):
        if stage.driven:
            fig.add_vrect(x0=start, x1=end, fillcolor=BLUE, opacity=.12, line_width=0, layer="below")
    fig.add_vline(x=trace.times[index], line_color=GREEN, line_width=2)
    fig.update_xaxes(title="Time (µs)", range=[0, trace.times[-1]])
    fig.update_yaxes(title=ylabel, range=y_range)
    return layout(fig)


def timeline(trace, stages, index):
    fig = go.Figure()
    boundary_times, amplitudes = [], []
    for stage, start, end in stage_ranges(trace, stages):
        value = stage.amplitude if stage.driven else 0.
        boundary_times.extend((start, end))
        amplitudes.extend((value, value))
        fig.add_vrect(x0=start, x1=end, fillcolor=BLUE if stage.driven else GRAY, opacity=.12,
                      line_width=0, layer="below")
        fig.add_annotation(x=(start+end)/2, y=.99, yref="paper",
                           text=stage.name, showarrow=False, yanchor="bottom")
    fig.add_scatter(x=boundary_times, y=amplitudes, name="B₁", line=dict(color=BLUE), showlegend=False)
    fig.add_vline(x=trace.times[index], line_color=GREEN, line_width=2)
    fig.update_xaxes(title="Time (µs)", range=[0, trace.times[-1]])
    fig.update_yaxes(title="Amplitude (mT)", rangemode="tozero")
    return layout(fig, 235)

