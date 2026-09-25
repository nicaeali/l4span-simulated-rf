import os

import geni.portal as portal
import geni.rspec.pg as pg
import geni.rspec.igext as ig
import geni.rspec.emulab as emulab
import geni.rspec.emulab.ansible

from geni.rspec.emulab.ansible import Role, RoleBinding, Override, Playbook


HEAD_CMD = "sudo -u `geni-get user_urn | cut -f4 -d+` -Hi /bin/sh -c 'EMULAB_ANSIBLE_NOAUTO=1 /local/repository/emulab-ansible-bootstrap/head.sh >/local/logs/setup.log 2>&1'"
TAIL_CMD = "sudo -u `geni-get user_urn | cut -f4 -d+` -Hi /bin/sh -c '/local/setup/ansible/run-automation.sh >> /local/logs/setup.log 2>&1'"
CLIENT_CMD = "sudo -u `geni-get user_urn | cut -f4 -d+` -Hi /bin/sh -c '/local/repository/emulab-ansible-bootstrap/client.sh >/local/logs/setup.log 2>&1'"
UBUNTU_IMG = "urn:publicid:IDN+emulab.net+image+emulab-ops//UBUNTU22-64-STD"
ANSIBLE_VENV = "/local/setup/venv/default/bin"
ANSIBLE_COLLECTIONS_DIR = "~/.ansible/collections/ansible_collections"
NEXTG_UTILS_COLLECTION_NS = "dustinmaas/nextg_utils"
NEXTG_UTILS_COLLECTION_REPO = "git+https://gitlab.flux.utah.edu/dmaas/ansible-nextg"
DATAPOND_COLLECTION_NS = "powder_data_lake/datapond_utils"
DATAPOND_COLLECTION_REPO = "git+https://gitlab.flux.utah.edu/anirudhkamath/ansible_datapond"
GALAXY_INSTALL_CMD_NEXTG = "{}/ansible-galaxy collection install {} >> /local/logs/setup.log 2>&1".format(ANSIBLE_VENV, NEXTG_UTILS_COLLECTION_REPO)
GALAXY_INSTALL_REQS_CMD_NEXTG = "{}/ansible-galaxy install -r {}/{}/requirements.yml >> /local/logs/setup.log 2>&1".format(ANSIBLE_VENV, ANSIBLE_COLLECTIONS_DIR, NEXTG_UTILS_COLLECTION_NS)
GALAXY_INSTALL_CMD_DATAPOND = "{}/ansible-galaxy collection install {} >> /local/logs/setup.log 2>&1".format(ANSIBLE_VENV, DATAPOND_COLLECTION_REPO)
GALAXY_INSTALL_REQS_CMD_DATAPOND = "{}/ansible-galaxy install -r {}/{}/requirements.yml >> /local/logs/setup.log 2>&1".format(ANSIBLE_VENV, ANSIBLE_COLLECTIONS_DIR, DATAPOND_COLLECTION_NS)

pc = portal.Context()
node_types = [
    ("d430", "Emulab, d430"),
    ("d740", "Emulab, d740"),
]

pc.defineParameter(
    name="deployric",
    description="Deploy ORAN SC RIC and xApp on the same node.",
    typ=portal.ParameterType.BOOLEAN,
    defaultValue=False,
)

pc.defineParameter(
    name="nodetype",
    description="Type of compute node to used.",
    typ=portal.ParameterType.STRING,
    defaultValue=node_types[0],
    legalValues=node_types,
    advanced=True,
)

pc.defineParameter(
    name="do_deploy",
    description="Run deploy scripts for OCUDU and srsRAN_4G",
    typ=portal.ParameterType.BOOLEAN,
    defaultValue=True,
    advanced=True,
)

pc.defineParameter(
    name="start_data_pond",
    description="Deploy data pond on the same node.",
    typ=portal.ParameterType.BOOLEAN,
    defaultValue=False,
)

pc.defineParameter(
    name="enable_vnc",
    description="Enable browser-based VNC server.",
    typ=portal.ParameterType.BOOLEAN,
    defaultValue=True,
    advanced=True,
)

params = pc.bindParameters()

tourDescription = """

### OCUDU with Open5GS and Simulated RF

This profile instantiates a single-node experiment for running and end to end 5G network using OCUDU 26.04 (gNodeB), srsRAN_4G 23.11 (UE), and Open5GS (in container) with IQ samples passed via ZMQ between the gNodeB and the UE. It requires a single Dell d430 compute node.

Optionally, you can also deploy a containerized ORAN SC RIC and xApp on the same node to demonstrate a 5G RAN Intelligent Controller (RIC) and xApp interacting with the gNodeB.

If ran with "Deploy data pond" selected, the instructions also highlights an example use case of publishing gNB logs and `ping` outputs to the data lake under 2 different runs:
- with default TDD configuration (6DL slots, 3UL slots)
- with a modified TDD configuration (8DL slots, 1UL slot)
"""
tourInstructions = """
## OCUDU with Open5GS and Simulated RF

This profile instantiates a single-node experiment for running and end to end 5G network using OCUDU 26.04 (gNodeB), srsRAN_4G 23.11 (UE), and Open5GS (in container) with IQ samples passed via ZMQ between the gNodeB and the UE.

Startup scripts will still be running when your experiment becomes ready. Watch the "Startup" column on the "List View" tab for your experiment and wait until all of the compute nodes show "Finished" before proceeding.

Note: You will be opening several SSH sessions on a single node. Using a terminal multiplexing solution like `screen` or `tmux`, both of which are installed on the image for this profile, is recommended.

After all startup scripts have finished...

In an SSH session on `node`:

```
# create a network namespace for the UE
sudo ip netns add ue1

# start the Open5GS container
cd /opt/ocudu/docker
sudo docker compose up 5gc
```

"""

if params.deployric:
    tourInstructions += \
    """
In another session

```
# start the ORAN SC RIC container
cd /opt/oran-sc-ric
sudo docker compose up
```

    """
if params.start_data_pond:
    tourInstructions += \
    """
### Data pond usage
Now we show how to publish gNB logs and `ping` outputs to the data pond set up for you.
The data pond resides locally on the node in the experiment and is private to your experiment.

We highlight how to use it with an example: Assume that you have two "runs" you wish to collect data for in this experiment:
- First run: measuring `ping` latency with default TDD configuration (6DL slots, 3UL slots)
- Second run: measuring the same, but with a modified TDD configuration (8DL slots, 1UL slot)

#### First run:
```
# install data pond requirements
cd /opt/producers/
sudo python -m venv .venv
source .venv/bin/activate
sudo pip install -r requirements.txt

# data pond- create your "datagroup" called POWDER_ENS
# a datagroup is a group of POWDER experiments coordinating together
sudo python clients/dlakec.py -d POWDER_ENS new-datagroup

# data pond- bind this experiment to your datagroup
# generally many experiments can be added to the same datagroup
# here we only have one
sudo python clients/dlakec.py -d POWDER_ENS new-experiment

# create your first run
sudo python clients/dlakec.py new-run

# add a descriptive note for what this run represents to you
sudo python clients/dlakec.py note "Testing latency at TDD config 6-3"
```

In another session
```
# start the gNodeB
sudo /opt/ocudu/build/apps/gnb/gnb -c /etc/ocudu/gnb.yml
```

Then, in another session, start reading the gNB logs and write it to table name `gnb_logs`
```
tail -f /tmp/gnb.log | sudo python clients/dlakec.py stdin gnb_logs
```

The AMF logs in the 5gc container should show a connection from the gNodeB via the N2 interface.

In a another session:

```
# start the UE
sudo /opt/srsRAN_4G/build/srsue/src/srsue /etc/srsran/ue.conf
```

As the UE attaches to the network, the AMF log and gNodeB process will show progress as a PDU session for the UE is eventually established.

At this point, you should be able to pass traffic across the network via the previously created namespace in yet another session on the same node, and push the logs into the data lake table `ping_latency`:

```
# start pinging the Open5GS data network
sudo ip netns exec ue1 ping -i 0.1 10.45.1.1 | sudo python clients/dlakec.py stdin iperf
```

#### Second run:

Now change the gNB configuration to modify the TDD configuration to 8DL 1UL:
```
...
cell_cfg:
  dl_arfcn: 368500
  band: 3
  channel_bandwidth_MHz: 10
  common_scs: 15
  plmn: "00101"
  tac: 7
  tdd_ul_dl_cfg:
    dl_ul_tx_period: 10                     # Optional INT (10). Sets the TDD pattern periodicity in slots. Supported: [2 - 80].
    nof_dl_slots: 8                         # Optional INT (6). Sets the number of consecutive full Downlink slots. Supported: [0 - 80].
    nof_dl_symbols: 8                       # Optional INT (8). Sets the number of Downlink symbols at the beginning of the slot following full Downlink slots. Supported: [0 - 13].
    nof_ul_slots: 1                         # Optional INT (3). Sets the number of consecutive full Uplink slots. Supported: [0 - 80].
    nof_ul_symbols: 0                       # Optional INT (0). Sets the number of Uplink symbols at the end of the slot preceding the first full Uplink slot. Supported: [0 - 13].
    pattern2:
      dl_ul_tx_period: 10                       # Optional INT (10). Sets the second TDD pattern periodicity in slots. Supported: [2 - 80].
      nof_dl_slots: 6                           # Optional INT (6). Sets the number of consecutive full Downlink slots in the second pattern. Supported: [0 - 80].
      nof_dl_symbols: 8                         # Optional INT (8). Sets the number of Downlink symbols in the special slot of the second pattern. Supported: [0 - 13].
      nof_ul_slots: 3                           # Optional INT (3). Sets the number of consecutive full Uplink slots in the second pattern. Supported: [0 - 80].
      nof_ul_symbols: 0                         # Optional INT (0). Sets the number of Uplink symbols in the special slot of the second pattern. Supported: [0 - 13].
...
```

And setup the new run, and do the same steps:

```
# create your first run
sudo python clients/dlakec.py new-run

# add a descriptive note for what this run represents to you
sudo python clients/dlakec.py note "Testing latency at TDD config 8-1"
```

In another session
```
# start the gNodeB
sudo /opt/ocudu/build/apps/gnb/gnb -c /etc/ocudu/gnb.yml
```

Then, in another session, start reading the gNB logs and write it to table name `gnb_logs`
```
tail -f /tmp/gnb.log | sudo python clients/dlakec.py stdin gnb_logs
```

In a another session:

```
# start the UE
sudo /opt/srsRAN_4G/build/srsue/src/srsue /etc/srsran/ue.conf
```

```
# start pinging the Open5GS data network
sudo ip netns exec ue1 ping -i 0.1 10.45.1.1 | sudo python clients/dlakec.py stdin iperf
```

#### Querying data

Enter the `spark-iceberg` container and start the PySpark REPL environment:

```
sudo docker exec -ti spark-iceberg bash
pyspark
Python 3.9.18 (main, Feb 13 2024, 10:59:02)
[GCC 10.2.1 20210110] on linux
Type "help", "copyright", "credits" or "license" for more information.
Setting default log level to "WARN".
To adjust logging level use sc.setLogLevel(newLevel). For SparkR, use setLogLevel(newLevel).
26/09/25 02:50:42 WARN NativeCodeLoader: Unable to load native-hadoop library for your platform... using builtin-java classes where applicable
26/09/25 02:50:43 WARN Utils: Service 'SparkUI' could not bind on port 4040. Attempting port 4041.
26/09/25 02:50:43 WARN Utils: Service 'SparkUI' could not bind on port 4041. Attempting port 4042.
Welcome to
      ____              __
     / __/__  ___ _____/ /__
    _\ \/ _ \/ _ `/ __/  '_/
   /__ / .__/\_,_/_/ /_/\_\   version 3.5.1
      /_/

Using Python version 3.9.18 (main, Feb 13 2024 10:59:02)
Spark context Web UI available at http://localhost:4042
Spark context available as 'sc' (master = local[*], app id = local-1790304643231).
SparkSession available as 'spark'.
>>>
```

See your tables (`gnb` and `ping_latency`):

```
>>> spark.sql("SHOW TABLES IN demo.default").show(truncate=False)
+---------+-------------------+-----------+
|namespace|tableName          |isTemporary|
+---------+-------------------+-----------+
|default  |current_experiments|false      |
|default  |current_runs       |false      |
|default  |datagroups         |false      |
|default  |experiments        |false      |
|default  |gnb                |false      |
|default  |ping_latency       |false      |
|default  |runs               |false      |
+---------+-------------------+-----------+
```

Each table lives in the `demo` catalog and the `default` namespace-- this means each table is named `demo.default.{table}`.
See your table's contents:

```
>>> spark.table("demo.default.gnb").show(5)
+--------------------+------------+--------------------+--------------------+----+--------------------+--------------------+
|       experiment_id|datagroup_id|              run_id|             payload|type|           timestamp|   arrival_timestamp|
+--------------------+------------+--------------------+--------------------+----+--------------------+--------------------+
|e868f656-62c5-4a7...|  POWDER_ENS|0accc4cc-4318-46f...|{"line": "2026-09...|line|2026-09-24T23:54:...|2026-09-24 23:54:...|
|e868f656-62c5-4a7...|  POWDER_ENS|0accc4cc-4318-46f...|{"line": "2026-09...|line|2026-09-24T23:54:...|2026-09-24 23:54:...|
|e868f656-62c5-4a7...|  POWDER_ENS|0accc4cc-4318-46f...|{"line": "2026-09...|line|2026-09-24T23:54:...|2026-09-24 23:54:...|
|e868f656-62c5-4a7...|  POWDER_ENS|0accc4cc-4318-46f...|{"line": "2026-09...|line|2026-09-24T23:54:...|2026-09-24 23:54:...|
|e868f656-62c5-4a7...|  POWDER_ENS|0accc4cc-4318-46f...|{"line": "2026-09...|line|2026-09-24T23:54:...|2026-09-24 23:54:...|
+--------------------+------------+--------------------+--------------------+----+--------------------+--------------------+
only showing top 5 rows
```

##### Runs

To see the runs that were involved in data collection:

```
>>> import pyspark.sql.functions as F
>>> spark.table("demo.default.runs").withColumn("arrival_timestamp", F.to_timestamp("arrival_timestamp")).dropDuplicates(["key", "value"]).sort("arrival_timestamp").show(truncate=False)
+------------+------------------------------------+----------+-------------------------------------------------------------+--------------------------+
|datagroup_id|run_id                              |key       |value                                                        |arrival_timestamp         |
+------------+------------------------------------+----------+-------------------------------------------------------------+--------------------------+
|POWDER_ENS  |e178bc8e-313c-42d6-b3b8-f5529efb6d11|started_at|2026-09-24T23:40:23.234559                                   |2026-09-24 23:40:33.972873|
|POWDER_ENS  |0accc4cc-4318-46fb-adb2-a320fb29cdc0|started_at|2026-09-24T23:48:29.812894                                   |2026-09-24 23:51:09.244992|
|POWDER_ENS  |0accc4cc-4318-46fb-adb2-a320fb29cdc0|note      |Testing bandwidth at 10MHz, 1842.5MHz rf simulated           |2026-09-24 23:51:20.675293|
|POWDER_ENS  |f9679fda-685d-434b-951e-d0879c12df4b|note      |Testing latency for 6-3 TDD config at 10MHz, 1842.5MHz rf sim|2026-09-25 00:27:41.526724|
|POWDER_ENS  |539e664e-9446-432c-97b9-6ec59c7f1025|started_at|2026-09-25T00:27:18.070911                                   |2026-09-25 00:30:16.407439|
|POWDER_ENS  |539e664e-9446-432c-97b9-6ec59c7f1025|started_at|2026-09-25T00:30:11.884443                                   |2026-09-25 00:30:16.407439|
|POWDER_ENS  |539e664e-9446-432c-97b9-6ec59c7f1025|note      |Testing latency for 8-1 TDD config at 10MHz, 1842.5MHz rf sim|2026-09-25 00:30:31.568976|
+------------+------------------------------------+----------+-------------------------------------------------------------+--------------------------+
```
> NOTE: Our current implementation can create duplicate entries in tables, so it is recommended to use `.dropDuplicates` when needed.

Use these to see data relevant to a specific run:

```
>>> df_run_6dl_3ul = spark.table("demo.default.gnb").filter(F.col("run_id") == "f9679fda-685d-434b-951e-d0879c12df4b").withColumn("timestamp", F.to_timestamp("timestamp")).sort("timestamp")
>>> df_run_8dl_1ul = spark.table("demo.default.gnb").filter(F.col("run_id") == "539e664e-9446-432c-97b9-6ec59c7f1025").withColumn("timestamp", F.to_timestamp("timestamp")).sort("timestamp")
... (do analysis)
```

To learn more on using PySpark, refer to [its documentation](https://archive.apache.org/dist/spark/docs/3.5.1/api/python/).

> NOTE: This version was using PySpark v3.5.1.
"""

else:

    tourInstructions += \
    """
In another session:

```
# start the gNodeB
sudo /opt/ocudu/build/apps/gnb/gnb -c /etc/ocudu/gnb.yml
```

The AMF logs in the 5gc container should show a connection from the gNodeB via the N2 interface.

In a forth session:

```
# start the UE
sudo /opt/srsRAN_4G/build/srsue/src/srsue /etc/srsran/ue.conf
```

As the UE attaches to the network, the AMF log and gNodeB process will show progress as a PDU session for the UE is eventually established.

At this point, you should be able to pass traffic across the network via the previously created namespace in yet another session on the same node:

```
# start pinging the Open5GS data network
sudo ip netns exec ue1 ping -i 0.1 10.45.1.1
```

    """

if params.deployric:
    tourInstructions += \
    """
In another session:

```
# start the xApp
cd /opt/oran-sc-ric
sudo docker compose exec python_xapp_runner ./kpm_mon_xapp.py --metrics=DRB.UEThpDl,DRB.UEThpUl --kpm_report_style=5
```

You should see action in the RIC container logs as the KPM monitor xApp recieves metrics from the gNodeB and UE.

    """

tourInstructions += \
    """
Note: When ZMQ is used by OCUDU/srsRAN_4G to pass IQ samples, if you restart either of the `gnb` or `srsue` processes, you must restart the other as well.

You can find more information about the open source 5G software used in this profile at:

https://open5gs.org
https://gitlab.com/ocudu/ocudu
    """

pc.verifyParameters()
request = pc.makeRequestRSpec()
request.addRole(
    Role(
        "single_node_oran",
        path="ansible",
        playbooks=[Playbook("single_node_oran", path="single_node_oran.yml")]
    )
)
request.addOverride(Override("ocudu_build_5gc", value="true"))

if params.deployric:
    request.addOverride(Override("ocudu_enable_du_e2", value="true"))
    request.addOverride(Override("ocudu_e2sm_kpm_enabled", value="true"))
if params.start_data_pond:
    request.addOverride(Override("start_data_pond", value="true"))

node = request.RawPC("node")
node.hardware_type = params.nodetype
if params.do_deploy or params.deployric:
    node.disk_image = UBUNTU_IMG
    node.bindRole(RoleBinding("single_node_oran"))
    node.addService(pg.Execute(shell="sh", command=HEAD_CMD))
    node.addService(pg.Execute(shell="sh", command=GALAXY_INSTALL_CMD_NEXTG))
    node.addService(pg.Execute(shell="sh", command=GALAXY_INSTALL_REQS_CMD_NEXTG))
    node.addService(pg.Execute(shell="sh", command=GALAXY_INSTALL_CMD_DATAPOND))
    node.addService(pg.Execute(shell="sh", command=GALAXY_INSTALL_REQS_CMD_DATAPOND))
    node.addService(pg.Execute(shell="sh", command=TAIL_CMD))
else:
    node.disk_image = "urn:publicid:IDN+emulab.net+image+CyberPowder2025:srsran5gsim-built"

if params.enable_vnc:
    node.startVNC()

tour = ig.Tour()
tour.Description(ig.Tour.MARKDOWN, tourDescription)
tour.Instructions(ig.Tour.MARKDOWN, tourInstructions)
request.addTour(tour)

pc.printRequestRSpec(request)
