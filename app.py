# Use st as a shorter name for Streamlit.
import streamlit as st

# Import Engine class to allow the application to interact with the simulated aircraft engine.
from simulator.engine import Engine

# Creates an Engine object so the application will have an engine to monitor.
engine = Engine()

# Configure settings for the Streamlit webpage.
st.set_page_config(
    page_title = "Aircraft Systems Monitor",
    layout = "wide"
)

# Display the title of the application.
st.title("Aircraft System Monitor")

# Brief description of the application's purpose.
st.write("An interactive aircraft systems monitoring and failure analysis program.")

# Creates a section to display the current status of the systems.
st.header("Aircraft System Status")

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
    st.success(engine.status)

# Display the fuel system status in the second column.
with col2:
    st.subheader("Fuel System")
    st.success("NORMAL")

# Display the electrical system status in the third column.
with col3:
    st.subheader("Electrical System")
    st.success("NORMAL")