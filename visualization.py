"""Plotly figures for the trajectory and experiment readouts."""
import numpy as np
import plotly.graph_objects as go

from physics.model import envelope, levels

BLUE, RED, GREEN, ORANGE, PURPLE, GRAY = "#64aaff", "#ff7187", "#54e2b4", "#ffb266", "#c6a1ff", "#92a5bc"
COLORS = (BLUE, "#8799ad", "#e5a0f2", "#b0a8a0", "#ffd17f", "#72d8ed")
PLOT_CONFIG = {"displaylogo": False, "scrollZoom": True}


def layout(fig, height=310):
    fig.update_layout(template="plotly_dark", height=height, paper_bgcolor="#101721",
                      plot_bgcolor="#151f2c", margin=dict(l=42, r=16, t=18, b=45),
                      legend=dict(orientation="h"), hovermode="closest", uirevision="nv")
    return fig


def path(fig, xyz, name, color, **line):
    fig.add_scatter3d(x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2], mode="lines",
                      name=name, line=dict(color=color, width=4, **line),
                      hoverinfo="skip")


def sphere(xyz, trace, stages, index, axis, options, camera_revision):
    elevation, azimuth = np.mgrid[0:np.pi:33j, 0:2*np.pi:65j]
    x, y, z = np.sin(elevation)*np.cos(azimuth), np.sin(elevation)*np.sin(azimuth), np.cos(elevation)
    fig = go.Figure(go.Surface(x=x, y=y, z=z, opacity=.10, showscale=False,
                               colorscale=[[0, "#487eae"], [1, "#85b5d8"]], hoverinfo="skip"))
    a = np.linspace(0, 2*np.pi, 100)
    for angle in np.linspace(0, np.pi, 6, endpoint=False):
        path(fig, np.column_stack((np.sin(a)*np.cos(angle), np.sin(a)*np.sin(angle), np.cos(a))),
             "Meridian", "#334960")
        fig.data[-1].showlegend = False
    for height in (-.75, -.5, 0, .5, .75):
        radial = np.sqrt(1-height**2)
        path(fig, np.column_stack((radial*np.cos(a), radial*np.sin(a), np.full_like(a, height))),
             "Latitude", "#3f5872")
        fig.data[-1].showlegend = False
    fig.add_surface(x=np.outer(np.linspace(0, 1, 5), np.cos(a)),
                    y=np.outer(np.linspace(0, 1, 5), np.sin(a)),
                    z=np.zeros((5, len(a))), opacity=.08, showscale=False,
                    colorscale=[[0, "#90a9cc"], [1, "#90a9cc"]], hoverinfo="skip")
    for unit in np.eye(3):
        path(fig, np.array([-1.1*unit, 1.1*unit]), "Axis", "#556c87")
        fig.data[-1].showlegend = False
    fig.add_scatter3d(x=[1.16, 0, 0, 0], y=[0, 1.16, 0, 0], z=[0, 0, 1.16, -1.16],
                      text=["X", "Y", "Z · |0⟩", "|1⟩"], mode="text", showlegend=False, hoverinfo="skip")
    x0, y0, z0 = xyz[index]
    if options["trajectory"] != "Hidden":
        limit = index + 1 if options["trajectory"] == "Traveled" else len(xyz)
        for j, stage in enumerate(stages):
            indices = np.flatnonzero(trace.stage_ids[:limit] == j)
            if not len(indices):
                continue
            stop = min(indices[-1] + 2, limit)
            points = xyz[indices[0]:stop]
            color = COLORS[j % len(COLORS)] if stage.driven else GRAY
            path(fig, points, stage.name, color, dash="solid" if stage.driven else "dot")
            stride = max(1, len(points)//7)
            locations = np.arange(stride, len(points), stride)
            if len(locations):
                tangent = points[locations] - points[locations-1]
                norm = np.linalg.norm(tangent, axis=1)
                mask = norm > 1e-12
                if np.any(mask):
                    cone(fig, points[locations][mask], tangent[mask]/norm[mask, None], color, .06)
    if options["axis"] and axis is not None and np.linalg.norm(axis) > 1e-12:
        direction = axis / np.linalg.norm(axis)
        path(fig, np.array([-direction, direction])*1.13, "Rotation axis", ORANGE, dash="dash")
        cone(fig, [1.13*direction], [direction], ORANGE, .11)
    if options["endpoints"]:
        for label, point, color in [("Initial", xyz[0], BLUE), ("Final", xyz[-1], PURPLE)]:
            fig.add_scatter3d(x=[point[0]], y=[point[1]], z=[point[2]], mode="markers",
                              marker=dict(size=5, color=color), name=label)
    tip = np.array([x0, y0, z0])
    path(fig, np.array([np.zeros(3), tip]), "Current state", GREEN)
    fig.data[-1].line.width = 9
    cone(fig, [tip], [tip], GREEN, .15)
    grid = dict(visible=False, range=[-1.24, 1.24])
    layout(fig, 520)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=4), scene=dict(aspectmode="cube",
                      uirevision=camera_revision, xaxis=grid, yaxis=grid, zaxis=grid,
                      camera=dict(eye=dict(x=1.42, y=1.48, z=.9))))
    return fig


def cone(fig, points, vectors, color, size):
    x, y, z = np.asarray(points).T
    u, v, w = np.asarray(vectors).T
    fig.add_cone(x=x, y=y, z=z, u=u, v=v, w=w, anchor="tip",
                 sizemode="raw", sizeref=size, colorscale=[[0, color], [1, color]],
                 showscale=False, hoverinfo="skip")


def signals(times, curves, index, ylabel, starts=()):
    fig = go.Figure()
    for name, values, color, dash in curves:
        fig.add_scatter(x=times, y=values, name=name, mode="lines",
                        line=dict(color=color, dash=dash), connectgaps=False)
    if index is not None:
        if len(starts) > 1:
            stage = np.searchsorted(starts, times[index], side="right") - 1
            end = starts[stage+1] if stage+1 < len(starts) else times[-1]
            fig.add_vrect(x0=starts[stage], x1=end, fillcolor=GREEN,
                          opacity=.07, line_width=0, layer="below")
        fig.add_vline(x=times[index], line_color=GREEN, line_width=1.5)
    for start in starts[1:]:
        fig.add_vline(x=start, line_color="#60758e", line_dash="dot")
    fig.update_xaxes(title="Time (µs)")
    fig.update_yaxes(title=ylabel)
    return layout(fig)


def timeline(trace, stages, index):
    amplitude, phase = np.zeros_like(trace.times), np.full_like(trace.times, np.nan)
    for j, stage in enumerate(stages):
        mask = trace.stage_ids == j
        if stage.driven:
            amplitude[mask] = stage.amplitude * envelope(stage.shape, (trace.times[mask]-trace.starts[j])/stage.duration)
            phase[mask] = stage.phase
    return (signals(trace.times, [("B₁ envelope", amplitude, BLUE, "solid")], index, "Amplitude (mT)", trace.starts),
            signals(trace.times, [("Programmed phase", phase, PURPLE, "solid")], index, "Phase (°)", trace.starts))


def energy_figures(field):
    fig, diagram = go.Figure(), go.Figure()
    fields = np.linspace(0, 10, 201)
    for label, curve, current, color, offset in zip(("mₛ = +1", "mₛ = 0", "mₛ = −1"),
                                                    np.array([levels(v) for v in fields]).T,
                                                    levels(field), (GRAY, BLUE, RED), (.15, 0, -.15)):
        fig.add_scatter(x=fields, y=curve, name=label, line=dict(color=color))
        fig.add_scatter(x=[field], y=[current], mode="markers", marker=dict(color=color, size=9),
                        showlegend=False)
        diagram.add_scatter(x=[offset, offset+1], y=[current, current], name=label,
                            line=dict(color=color, width=4), mode="lines")
    fig.add_vline(x=field, line_color=GREEN)
    fig.update_xaxes(title="Axial field B₀ (mT)")
    diagram.update_xaxes(visible=False)
    for chart in (fig, diagram):
        chart.update_yaxes(title="Energy / h (MHz)")
    return layout(diagram, 370), layout(fig, 370)

