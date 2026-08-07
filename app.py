# Use st as a shorter name for Streamlit.
import streamlit as st

# Import EventLogger class to allow the application to display the time and messages associated with events.
from simulator.event_logger import EventLogger

# Import Engine class to allow the application to interact with the simulated aircraft engine.
from simulator.engine import Engine

# Import the FuelSystem class to allow the application to interact with the simulated aircraft fuel system.
from simulator.fuel_system import FuelSystem

# Import the ElectricalSystem class to allow the application to interaction with the simulated aircraft electrical system.
from simulator.electrical_system import ElectricalSystem

# Import the SystemController class to coordinate interactions between the aircraft systems.
from simulator.system_controller import SystemController

# Import predefined aircraft scenarios to simulate different operating conditions.
from simulator.scenarios import (
    NORMAL_FLIGHT,
    HIGH_ALTITUDE,
    ENGINE_STRESS,
    ELECTRICAL_FAULT
)

# Import Simulation class to update aircraft systems based on the selected scenarios.
from simulator.simulation import Simulation

# Creates an EventLogger object so the application will have an event log to monitor.
# session_state keeps the same EventLogger object between each run of the application in Streamlit.
if "event_logger" not in st.session_state:
    st.session_state.event_logger = EventLogger()

event_logger = st.session_state.event_logger

if not event_logger.events:
    event_logger.log_event(
        "Aircraft systems monitoring active."
    )

# Creates an Engine object so the application will have an engine to monitor.
# session_state keeps the same Engine object between each run of the application in Streamlit.
if "engine" not in st.session_state:
    st.session_state.engine = Engine()

engine = st.session_state.engine

# Creates an FuelSystem object so the application will have a fuel system to monitor.
# session_state keeps the same FuelSystem object between each run of the application in Streamlit.
if "fuel_system" not in st.session_state:
    st.session_state.fuel_system = FuelSystem()

fuel_system = st.session_state.fuel_system

# Creates an ElectricalSystem object so the application has an electrical system to monitor.
# session_state keeps the same ElectricalSystem object between each run of the application in Streamlit.
if "electrical_system" not in st.session_state:
    st.session_state.electrical_system = ElectricalSystem()

electrical_system = st.session_state.electrical_system

# Creates a SystemController object so the apllication can coordinate interactions and dependencies between the aircraft systems.
# session_state keeps the same SystemController object between each run of the application in Streamlit.
if "system_controller" not in st.session_state:
    st.session_state.system_controller = SystemController(engine, fuel_system, electrical_system)

system_controller = st.session_state.system_controller

# Creates a Simulation object to control aircraft behavior under the selected scenario.
if "simulation" not in st.session_state:
    st.session_state.simulation = Simulation(
        NORMAL_FLIGHT,
        engine,
        fuel_system,
        electrical_system
    )

simulation = st.session_state.simulation

# Configure settings for the Streamlit webpage.
st.set_page_config(
    page_title = "Aircraft Systems Monitor",
    layout = "wide"
)

# Display the title of the application.
st.title("Aircraft Systems Monitor")

# Brief description of the application's purpose.
st.write("An interactive aircraft systems monitoring and failure analysis program.")

# Allows the user to select the current aircraft operating scenario.
st.divider()

st.subheader("Flight Scenario Selection")

selected_scenario = st.selectbox(
    "Choose operating scenario:",
    [
        NORMAL_FLIGHT,
        HIGH_ALTITUDE,
        ENGINE_STRESS,
        ELECTRICAL_FAULT
    ],
    format_func=lambda scenario: scenario.name
)

# Updates the simulation with the scenario selected by the user.
simulation.scenario = selected_scenario

# Display information about the selected operating scenario.
st.write(selected_scenario.description)

# Button that progresses the simulation by a step.
if st.button("Run Simulation Step"):

    # Update aircraft systems based on the selected scenario.
    simulation.update()

    # Record the simulation step in the event log.
    event_logger.log_event(
        f"Simulation step completed: {selected_scenario.name}"
    )

    st.rerun()

# Creates a section to display the current status of the systems.
st.header("Aircraft Systems Status")

# Each column is stored in a variable to later add information to each one.
col1, col2, col3 = st.columns(3)

# Display the engine status in the first column.
with col1:
    st.subheader("Engine")

    # Display the engine's current temperature.
    st.write(f"Temperature: {engine.temperature} °C")

    # Display the engine's current pressure.
    st.write(f"Pressure: {engine.pressure} PSI")

    # Display the engine's current rotational speed.
    st.write(f"Speed: {engine.rpm} RPM")

    # Display the engine's current status from the Engine object.
    if engine.status == "NORMAL":
        st.success(engine.status)
    else:
        st.error(engine.status)

    # Creates a button that activates the simulated overheating.
    if st.button("Simulate Engine Overheat"):
        engine.overheat()

        event_logger.log_event(
            "Engine temperature has surpassed operating threshold."
        )

        st.rerun()

    # Creates a button that returns the engine to normal state.
    if st.button("Reset Engine"):
        engine.reset()

        event_logger.log_event(
            "Engine has been successfully reset."
        )

        st.rerun()

# Display the fuel system status in the second column.
with col2:
    st.subheader("Fuel System")

    # Display the current fuel level.
    st.write(f"Fuel Level: {fuel_system.fuel_level}%")

    # Display the current fuel pressure.
    st.write(f"Pressure: {fuel_system.pressure} PSI")

    # Display the fuel system's current status.
    if fuel_system.status == "NORMAL":
        st.success(fuel_system.status)
    elif fuel_system.status == "WARNING":
        st.warning(fuel_system.status)
    else:
        st.error(fuel_system.status)

    # Creates a button that activates the simulated low fuel event.
    if st.button("Simulate Low Fuel"):
        fuel_system.low_fuel()

        event_logger.log_event(
            "Fuel level has dropped below the minimum threshold."
        )

        st.rerun()

    # Creates a button that returns the fuel system to its normal state.
    if st.button("Reset Fuel System"):
        fuel_system.reset()

        event_logger.log_event(
            "Fuel system has been successfully reset."
        )

        st.rerun()

# Display the electrical system status in the third column.
with col3:
    st.subheader("Electrical System")

    # Display the current electrical system voltage.
    st.write(f"Voltage: {electrical_system.voltage} V")

    # Display the electrical system's current status.
    if electrical_system.status == "NORMAL":
        st.success(electrical_system.status)
    elif electrical_system.status == "WARNING":
        st.warning(electrical_system.status)
    else:
        st.error(electrical_system.status)

    # Creates a button that activates the simulated electrical power failure.
    if st.button("Simulate Power Failure"):
        electrical_system.power_failure()

        # Check whether the electrical power failure affects the other aircraft systems.
        system_controller.check_dependencies()

        event_logger.log_event(
            "Electrical power failure has been detected."
        )

        st.rerun()

    # Creates a button that returns the electrical system to its normal state.
    if st.button("Reset Electrical System"):
        electrical_system.reset()

        # Check whether restoring electrical power also restores the individual aircraft systems.
        system_controller.check_dependencies()

        event_logger.log_event(
            "Electrical system has been successfully reset."
        )

        st.rerun()

# Adding an event log section to application.
st.divider()

st.subheader("Event Log")

for event in reversed(event_logger.events):
    st.write(event)

