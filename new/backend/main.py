from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel, Field, ConfigDict

from parameters import SimulationParameters
from simos_engine import SimOSEngine


# ==========================================
# FastAPI application
# ==========================================

app = FastAPI(
    title="NV Center Bloch Sphere Simulator",
    version="1.0.0"
)


# ==========================================
# Frontend communication
# ==========================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500"
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"]
)


# ==========================================
# Simulation request model
# ==========================================

class SimulationRequest(BaseModel):

    model_config = ConfigDict(
        allow_inf_nan=False,
        extra="forbid"
    )

    # Hamiltonian selection
    mode: Literal["lab", "exact", "rwa"] = "rwa"

    # Parameter input mode
    input_mode: Literal[
        "physical", "angular"
    ] = "angular"

    # Physical parameters
    D: float = Field(default=2870, ge=0)
    gamma: float = Field(default=2.8, gt=0)

    B0: float | None = None
    B1: float | None = Field(default=None, ge=0)
    f: float | None = Field(default=None, ge=0)

    # Angular frequency parameters
    omega_L: float | None = None
    omega_R: float | None = Field(
        default=None, ge=0
    )
    omega_MW: float | None = Field(
        default=None, ge=0
    )

    # Microwave phase in radians
    phase: float = 0.0

    # Initial state angles in degrees
    theta: float = Field(
        default=0.0, ge=0, le=180
    )

    phi: float = Field(
        default=0.0, ge=0, le=360
    )

    # Simulation duration in microseconds
    total_time: float = Field(ge=0)

    # Numerical settings
    steps_per_cycle: int | None = Field(
        default=None, gt=0
    )

    output_points: int = Field(
        default=500, ge=2, le=10000
    )


# ==========================================
# Parameter construction
# ==========================================

def build_parameters(request: SimulationRequest):

    if request.input_mode == "physical":

        if (
            request.B0 is None
            or request.B1 is None
            or request.f is None
        ):
            raise ValueError(
                "Physical mode requires B0, B1 and f."
            )

        return SimulationParameters.from_physical(
            D=request.D,
            gamma=request.gamma,
            B0=request.B0,
            B1=request.B1,
            f=request.f,
            phase=request.phase
        )

    else:

        if (
            request.omega_L is None
            or request.omega_R is None
            or request.omega_MW is None
        ):
            raise ValueError(
                "Angular mode requires omega_L, "
                "omega_R and omega_MW."
            )

        return SimulationParameters.from_angular(
            omega_L=request.omega_L,
            omega_R=request.omega_R,
            omega_MW=request.omega_MW,
            phase=request.phase
        )


# ==========================================
# Hamiltonian serialization
# ==========================================

def serialize_hamiltonian(H):

    matrix = H.full()

    return [
        [
            {
                "re": float(value.real),
                "im": float(value.imag)
            }
            for value in row
        ]
        for row in matrix
    ]


# ==========================================
# Backend status endpoint
# ==========================================

@app.get("/")
def backend_status():

    return {
        "status": "running",
        "backend": "SimOS",
        "simulator": "NV Center Bloch Sphere"
    }


# ==========================================
# Simulation endpoint
# ==========================================

@app.post("/simulate")
def simulate(request: SimulationRequest):

    try:

        # Construct simulation parameters
        p = build_parameters(request)

        # Create simulation engine
        engine = SimOSEngine()

        # Run quantum state propagation
        results = engine.simulate(
            mode=request.mode,
            p=p,
            total_time=request.total_time,
            theta=request.theta,
            phi=request.phi,
            steps_per_cycle=request.steps_per_cycle,
            output_points=request.output_points
        )

        # Construct selected Hamiltonian
        ham = engine.select_hamiltonian(
            request.mode, p
        )

        # Add Hamiltonian matrices to trajectory
        for point in results:

            H = ham.hamiltonian(point["t"])

            point["hamiltonian"] = (
                serialize_hamiltonian(H)
            )

        # Determine numerical resolution
        if request.mode == "rwa":

            steps_per_cycle = None

        elif request.steps_per_cycle is None:

            steps_per_cycle = (
                engine.default_steps_per_cycle(
                    request.mode
                )
            )

        else:

            steps_per_cycle = request.steps_per_cycle

        # Return simulation results
        return {
            "mode": request.mode,

            "input_mode": request.input_mode,

            "parameters": {
                "omega_L": float(p.omega_L),
                "omega_R": float(p.omega_R),
                "omega_MW": float(p.omega_MW),
                "delta": float(p.delta),
                "phase": float(p.phase)
            },

            "initial_state": {
                "theta": request.theta,
                "phi": request.phi
            },

            "total_time": request.total_time,

            "output_points": len(results),

            "steps_per_cycle": steps_per_cycle,

            "results": results
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error