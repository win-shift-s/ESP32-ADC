import os
import errno
import csv
import numpy as np
import matplotlib.pyplot as plt
from obspy.clients.fdsn import Client
from obspy import read, read_inventory

# === Constants ===
DURATION_SEC = 20  # Duration (seconds) of mseed data to use
SCALING_FACTOR = 3  # Increase ACC amplitude by this much


# === Functions ===
def get_stream_with_resp(station):

    # read data
    stream_path = './mseed-data/' + station + '.mseed'
    if os.path.exists(stream_path):
        print(f"Reading data stream for {station}")
        stream = read(stream_path)  # Saved stream to be read in ./mseed-data directory
    else:
        raise FileNotFoundError(
            errno.ENOENT, os.strerror(errno.ENOENT), stream_path)

    # read inventory
    inv_path = './inv-data/' + station + '.xml'
    if os.path.exists(inv_path):
        print(f"Reading inventory for {station}")
        inv = read_inventory(inv_path)
    else:
        # tr = stream[0]
        # network = tr.stats.network
        # s = tr.stats.station

        print(f"Downloading inventory for {station}")
        rs = Client('https://stationview.raspberryshake.org', _discover_services=False)
        inv = rs.get_stations(network="AM", station=station, level='RESP')
        inv.write(inv_path, format='STATIONXML')

    stream.attach_response(inv)

    return stream


def scale_stream(stream_with_resp, scaling_factor=2):
    for trace in stream_with_resp:
        trace.data = trace.data*scaling_factor

    return stream_with_resp


def get_disp_as_list(stream_with_resp, channel):

    channel_trace = stream_with_resp.select(channel=channel)[0]

    # deconv to DISP
    disp_trace = channel_trace.copy()
    disp_trace = disp_trace.remove_response(output='DISP')
    disp_trace.detrend("spline", order=2, dspline=50)
    sampling_rate = int(disp_trace.stats.sampling_rate)
    disp_trace.data = disp_trace.data[:DURATION_SEC*sampling_rate]  # get only first 20 seconds

    return disp_trace.data.tolist(), sampling_rate


def save_disp_csv(east_disp, north_disp, sampling_rate):

    output_path = f"mseed-data/{station}_disps.csv"

    # Create output directory if it doesn't exist
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Create time vector (seconds)
    num_samples = len(east_disp)
    time = np.arange(num_samples) / sampling_rate

    # Write CSV with header: time, east_disp, north_disp
    with open(output_path, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(["time", "east_disp"]) # Header
        for t, e in zip(time, east_disp):
            writer.writerow([f"{t:.6f}", f"{e:.12f}"])

    print(f"Saved displacement data to {output_path}")
    print(f"Sampling Rate: {sampling_rate}")
    print(f"Num samples: {len(east_disp)}")

    # output_path = f"mseed-data/{station}_disps.csv"

    # # Create output directory if it doesn't exist
    # os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # # Write CSV
    # with open(output_path, mode='w', newline='') as file:
    #     writer = csv.writer(file)
    #     writer.writerow(["east_disp", "north_disp"])  # Header
    #     writer.writerows(zip(east_disp, north_disp))

    # print(f"Saved displacement data to {output_path}")
    # print(f"Sampling Rate: {sampling_rate}")
    # print(f"Num samples: {len(east_disp)}")


def create_disp_plots(east_disp, north_disp, sampling_rate, station,
                      resultant_intensity, e_int, n_int):

    # Checks
    assert len(east_disp) == len(north_disp), "Displacement lengths must match"
    num_samples = len(east_disp)

    # Create time array for the displacement data
    new_duration = num_samples / sampling_rate  # New duration in seconds
    time = np.linspace(0, new_duration, num_samples)

    # Plot velocity_data using matplotlib
    fig, axs = plt.subplots(nrows=2, ncols=1, figsize=(12, 8), sharex=True)

    # Plot East displacement
    axs[0].plot(time, east_disp, color='red')
    axs[0].set_ylabel(f"East Disp (m) -- Int {e_int}")

    # Plot North displacement
    axs[1].plot(time, north_disp, color='green')
    axs[1].set_ylabel(f"North Disp (m) -- Int {n_int}")
    axs[1].set_xlabel("Time (seconds)")

    # Add overall title
    fig.suptitle(f"Displacement Data for {station} -- Resultant Intensity {resultant_intensity}")

    # Layout adjustment
    plt.tight_layout(rect=[0, 0, 1, 0.95])  # leave space for the suptitle

    # Create output directory if it doesn't exist
    output_path = f"./mseed-data/{station}_plots.png"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Save the plot as an image
    plt.savefig(output_path)


def get_resultant_intensity(stream_with_resp, channel1="ENE", channel2="ENZ"):

    acc_traces = [
        stream_with_resp.select(channel=channel1)[0],
        stream_with_resp.select(channel=channel2)[0]
    ]

    indiv_intensities = []
    for acc_trace in acc_traces:
        acc_trace.remove_response(output='ACC')  # applies on self

        # get only first 20 seconds
        sampling_rate = int(acc_trace.stats.sampling_rate)
        acc_trace.data = acc_trace.data[:DURATION_SEC*sampling_rate]

        pga_in_ms2, pga_in_g = get_pga(acc_trace.data)
        print(f"{acc_trace.stats.channel} PGA: {pga_in_ms2:.2} m/s2 -- {pga_in_g:.2} g")

        intensity = g_to_intensity(pga_in_g)
        print(f"{acc_trace.stats.channel} Intensity {intensity}")

        indiv_intensities.append(intensity)

    resultant_acc = np.sqrt(acc_traces[0].data**2 + acc_traces[1].data**2)
    for acc in (acc_traces[0].data, acc_traces[1].data, resultant_acc):
        print('MAX:', np.max(acc))

    pga_in_ms2, pga_in_g = get_pga(resultant_acc)
    print(f"Resultant PGA: {pga_in_ms2:.2} m/s2 -- {pga_in_g:.2} g")

    resultant_intensity = g_to_intensity(pga_in_g)
    print(f"Resultant Intensity {resultant_intensity}")

    return resultant_intensity, indiv_intensities


def get_pga(acceleration_data):
    """
    Calculate the Peak Ground Acceleration (PGA) in m/s² and g.

    Parameters:
        acceleration_data (numpy.ndarray): Array of acceleration values in m/s².

    Returns:
        tuple: PGA in m/s² and PGA in g.
    """

    # Calculate PGA in m/s² (absolute maximum value in the data)
    pga_in_ms2 = np.max(np.abs(acceleration_data))

    # Convert PGA to g (divide by 9.80665 m/s²)
    g_conversion_factor = 9.80665
    pga_in_g = pga_in_ms2 / g_conversion_factor

    return pga_in_ms2, pga_in_g


def g_to_intensity(g):
    '''
    Get the intensity of the earthquake given the g value. The g value is the ratio of
    the ground acceleration over the acceleration due to gravity. If g is 1, that means
    the acceleration of the ground is as fast as the acceleration due to gravity which
    is... pretty intense 👀 (see intensity scale below)

    :param g: the g value
    :type g: float
    :return: The corresponding intensity of the computed g value
    :rtype: str

    Copied from RSUDP code.
    Based on ShakeMap Instrumental Intensity Scale by Wald et all, 1999.
    '''

    intensity_scale = {
        (0, 0.00170): 'I',
        (0.00170, 0.01400): 'II-III',
        (0.01400, 0.03900): 'IV',
        (0.03900, 0.09200): 'V',
        (0.09200, 0.18000): 'VI',
        (0.18000, 0.34000): 'VII',
        (0.34000, 0.65000): 'VIII',
        (0.65000, 1.24000): 'IX',
        (1.24000, 5): 'X+',
    }

    intensity = 'X+'
    for i in intensity_scale:
        if i[0] < g < i[1]:
            intensity = intensity_scale[i]

    return intensity


if __name__ == '__main__':
    station_list = {"R257C", "RBF09"}
    for station in station_list:
        stream_with_resp = get_stream_with_resp(station)
        stream_with_resp = scale_stream(stream_with_resp, SCALING_FACTOR)
        east_disp, sampling_rate = get_disp_as_list(stream_with_resp, "ENE")
        north_disp, sampling_rate2 = get_disp_as_list(stream_with_resp, "ENZ")  # In meters
        resultant_intensity, [e_int, n_int] = get_resultant_intensity(stream_with_resp, "ENE", "ENZ")

        assert sampling_rate == sampling_rate2, "Sampling rates must match"
        assert len(east_disp) == len(north_disp), "Displacement lengths must match"

        save_disp_csv(east_disp, north_disp, sampling_rate)
        create_disp_plots(east_disp, north_disp, sampling_rate, station,
                        resultant_intensity, e_int, n_int)
