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

### OCUDU with Open5GS and Simulated RF with data pond

This profile instantiates a single-node experiment for running and end to end 5G network using OCUDU 26.04 (gNodeB), srsRAN_4G 23.11 (UE), and Open5GS (in container) with IQ samples passed via ZMQ between the gNodeB and the UE. 
It requires a single Dell d430 compute node.

Optionally, it can also deploy a "data pond"- a private data lake to store your data as you run experiments in simulated mode.

Optionally, you can also deploy a containerized ORAN SC RIC and xApp on the same node to demonstrate a 5G RAN Intelligent Controller (RIC) and xApp interacting with the gNodeB.
"""

tourInstructions = ""
if params.start_data_pond:
    tourInstructions += """
## OCUDU with Open5GS and Simulated RF with data pond
"""
else:
    tourInstructions += """
## OCUDU with Open5GS and Simulated RF
"""

tourInstructions += """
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

In another session
```
# install data pond requirements
cd /opt/producers/
sudo python -m venv .venv
source .venv/bin/activate
sudo pip install -r requirements.txt

# data pond- create your "datagroup" called TDD_TESTING
# a datagroup is a group of POWDER experiments coordinating together
sudo python /opt/producers/clients/dlakec.py -d TDD_TESTING new-datagroup

# data pond- bind this experiment to your datagroup
# generally many experiments can be added to the same datagroup
# here we only have one
sudo python  /opt/producers/clients/dlakec.py -d TDD_TESTING new-experiment

# create your first run
sudo python /opt/producers/clients/dlakec.py new-run

# add a descriptive note for what this run represents to you
sudo python /opt/producers/clients/dlakec.py note "Testing latency at TDD config 6-3"
```

Here we are not changing anything in the gNB configuration `/etc/ocudu/gnb.yml`
It has the default `tdd_ul_dl_cfg` as defined in https://docs.ocudu.org/user_manual/config_reference/.

In the same session, run:
```
# start the gNodeB
sudo /opt/ocudu/build/apps/gnb/gnb -c /etc/ocudu/gnb.yml
```

Then, in another session, start reading the gNB logs and write it to table name `gnb_logs`
```
tail -f /tmp/gnb.log | sudo python /opt/producers/clients/dlakec.py stdin gnb_logs
```

The AMF logs in the 5gc container should show a connection from the gNodeB via the N2 interface.

In a another session:

```
# start the UE
sudo /opt/srsRAN_4G/build/srsue/src/srsue /etc/srsran/ue.conf
```

As the UE attaches to the network, the AMF log and gNodeB process will show progress as a PDU session for the UE is eventually established.

At this point, you should be able to pass traffic across the network via the previously created namespace in yet another session on the same node, and push the logs into the data lake table `ping`:

```
# start pinging the Open5GS data network
sudo ip netns exec ue1 ping -i 0.1 10.45.1.1 | sudo python /opt/producers/clients/dlakec.py stdin ping
```

Run the experiment as long as needed (~20 seconds at least). Then, kill the ping, the UE, the `tail -f` command to publish gNB logs, and the gNB.

The gNB and ping data lake publishers you ran will asynchronously show progress as such:
```
user@node:~$ tail -f /tmp/gnb.log | sudo python /opt/producers/clients/dlakec.py stdin gnb_logs
...+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+
... (truncated)
```

`+` means a line was published and `.` means a line was read from STDIN.

#### Second run:

Now we will change the gNB configuration from the default TDD configuration of 6DL 3UL, to modify the TDD configuration to 8DL 1UL.

Open `/etc/ocudu/gnb.yml` (`sudo vim /etc/ocudu/gnb.yml`) and add the change below (start from `------> CHANGE STARTS HERE <------ #`)
```
...
cell_cfg:
  dl_arfcn: 368500
  band: 3
  channel_bandwidth_MHz: 10
  common_scs: 15
  plmn: "00101"
  tac: 7
  # ------> CHANGE STARTS HERE <------ #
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
  # ------> CHANGE ENDS HERE <------ #  
...
```

And setup the new run, and do the same steps:

```
# create your second run
sudo python /opt/producers/clients/dlakec.py new-run

# add a descriptive note for what this run represents to you
sudo python /opt/producers/clients/dlakec.py note "Testing latency at TDD config 8-1"
```

In the same session, start the second experiment run by running the same experiment steps as before:
```
# start the gNodeB
sudo /opt/ocudu/build/apps/gnb/gnb -c /etc/ocudu/gnb.yml
```

Then, in another session, start reading the gNB logs and write it to table name `gnb_logs`
```
tail -f /tmp/gnb.log | sudo python /opt/producers/clients/dlakec.py stdin gnb_logs
```

In a another session:

```
# start the UE
sudo /opt/srsRAN_4G/build/srsue/src/srsue /etc/srsran/ue.conf
```

```
# start pinging the Open5GS data network
sudo ip netns exec ue1 ping -i 0.1 10.45.1.1 | sudo python /opt/producers/clients/dlakec.py stdin ping
```

Run the experiment as long as needed (~20 seconds at least). Then, kill the ping, the UE, the `tail -f` command to publish gNB logs, and the gNB.

The gNB and ping data lake publishers you ran will asynchronously show progress as such:
```
user@node:~$ tail -f /tmp/gnb.log | sudo python /opt/producers/clients/dlakec.py stdin gnb_logs
...+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+.+
... (truncated)
```

#### Querying data

Enter the `spark-iceberg` container and start the PySpark REPL environment:

```
(.venv) user@node:/opt/producers$ sudo docker exec -ti spark-iceberg bash
root@e4b809f01579:/opt/spark# pyspark
Python 3.9.18 (main, Feb 13 2024, 10:59:02)
[GCC 10.2.1 20210110] on linux
Type "help", "copyright", "credits" or "license" for more information.
Setting default log level to "WARN".
To adjust logging level use sc.setLogLevel(newLevel). For SparkR, use setLogLevel(newLevel).
26/09/25 19:26:03 WARN NativeCodeLoader: Unable to load native-hadoop library for your platform... using builtin-java classes where applicable
26/09/25 19:26:04 WARN Utils: Service 'SparkUI' could not bind on port 4040. Attempting port 4041.
26/09/25 19:26:04 WARN Utils: Service 'SparkUI' could not bind on port 4041. Attempting port 4042.
Welcome to
      ____              __
     / __/__  ___ _____/ /__
    _\ \/ _ \/ _ `/ __/  '_/
   /__ / .__/\_,_/_/ /_/\_\   version 3.5.1
      /_/

Using Python version 3.9.18 (main, Feb 13 2024 10:59:02)
Spark context Web UI available at http://localhost:4042
Spark context available as 'sc' (master = local[*], app id = local-1790364364714).
SparkSession available as 'spark'.
>>>
```

Each `pyspark` session pre-loads a `spark` variable/object you can use to interact with the Apache Iceberg data lake tables.
See your tables (`gnb_logs` and `ping`):

```
>>> spark.sql("SHOW TABLES IN demo.default").show(truncate=False)
+---------+-------------------+-----------+
|namespace|tableName          |isTemporary|
+---------+-------------------+-----------+
|default  |current_experiments|false      |
|default  |current_runs       |false      |
|default  |datagroups         |false      |
|default  |experiments        |false      |
|default  |gnb_logs           |false      |
|default  |ping               |false      |
|default  |runs               |false      |
+---------+-------------------+-----------+
```

Each table lives in the `demo` catalog and the `default` namespace-- this means each table is named `demo.default.{table}`.

You can see your table's contents by using the `spark.table("<TABLE_NAME>").show()` API as shown below:

```
>>> spark.table("demo.default.gnb_logs").show(5) # <--- shows 5 (randomly selected) rows
+--------------------+------------+--------------------+--------------------+----+--------------------+--------------------+
|       experiment_id|datagroup_id|              run_id|             payload|type|           timestamp|   arrival_timestamp|
+--------------------+------------+--------------------+--------------------+----+--------------------+--------------------+
|95370b29-d061-4cd...| TDD_TESTING|b06d540f-ba3d-4b4...|{"line": "2026-09...|line|2026-09-25T19:19:...|2026-09-25 19:20:...|
|95370b29-d061-4cd...| TDD_TESTING|b06d540f-ba3d-4b4...|{"line": "2026-09...|line|2026-09-25T19:19:...|2026-09-25 19:20:...|
|95370b29-d061-4cd...| TDD_TESTING|b06d540f-ba3d-4b4...|{"line": "2026-09...|line|2026-09-25T19:19:...|2026-09-25 19:20:...|
|95370b29-d061-4cd...| TDD_TESTING|b06d540f-ba3d-4b4...|{"line": "2026-09...|line|2026-09-25T19:19:...|2026-09-25 19:20:...|
|95370b29-d061-4cd...| TDD_TESTING|b06d540f-ba3d-4b4...|{"line": "2026-09...|line|2026-09-25T19:19:...|2026-09-25 19:20:...|
+--------------------+------------+--------------------+--------------------+----+--------------------+--------------------+
only showing top 5 rows
```

To see all values in select columns, use the `select()` API, and with `show(truncate=False)`:

```
>>> spark.table("demo.default.gnb_logs").select(["timestamp", "payload"]).show(3, truncate=False)
+--------------------------+---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------+
|timestamp                 |payload                                                                                                                                                                                                  |
+--------------------------+---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------+
|2026-09-25T19:19:31.110713|{"line": "2026-09-25T19:19:31.092801 [PHY     ] [I] [   562.4] PDCCH: rnti=0x4601 ss_id=2 format=0_0 cce=0 al=2 t=33.2us\n"}                                                                             |
|2026-09-25T19:19:31.111112|{"line": "2026-09-25T19:19:31.096217 [SCHED   ] [I] [   562.8] Slot decisions pci=1 t=20us (0 PDSCHs, 1 PUSCH, 0 PUCCHs): UL: ue=0 rnti=0x4601 h_id=0 ss_id=2 rb=[0..24) newtx=true rv=0 tbs=528 k2=4\n"}|
|2026-09-25T19:19:31.187209|{"line": "2026-09-25T19:19:31.097482 [PHY     ] [I] [   562.6] PUCCH: rnti=0x4601 format=2 prb=[7, 8) prb2=na symb=[4, 6) csi1=1111 sinr=11.4dB t=42.3us\n"}                                             |
+--------------------------+---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------+
only showing top 3 rows
```

##### Runs

To see the runs that were involved in data collection, in ascending order (earlier runs come on top):

```
>>> import pyspark.sql.functions as F
>>> spark.table("demo.default.runs").withColumn("arrival_timestamp", F.to_timestamp("arrival_timestamp")).dropDuplicates(["key", "value"]).sort("arrival_timestamp").show(truncate=False)
+------------+------------------------------------+----------+---------------------------------+--------------------------+
|datagroup_id|run_id                              |key       |value                            |arrival_timestamp         |
+------------+------------------------------------+----------+---------------------------------+--------------------------+
|TDD_TESTING |de0118e1-3060-4e2b-a20f-c2bdd0cc166e|started_at|2026-09-25T19:09:47.888560       |2026-09-25 19:09:59.234508|
|TDD_TESTING |b06d540f-ba3d-4b40-8f53-4b4ae3dcf207|started_at|2026-09-25T19:11:53.409549       |2026-09-25 19:14:16.545834|
|TDD_TESTING |b06d540f-ba3d-4b40-8f53-4b4ae3dcf207|note      |Testing latency at TDD config 6-3|2026-09-25 19:14:21.165135|
|TDD_TESTING |4877bdbc-8394-45f0-aae5-597cf7fb7a1d|started_at|2026-09-25T19:23:16.541360       |2026-09-25 19:23:21.424526|
|TDD_TESTING |4877bdbc-8394-45f0-aae5-597cf7fb7a1d|note      |Testing latency at TDD config 8-1|2026-09-25 19:23:23.447234|
+------------+------------------------------------+----------+---------------------------------+--------------------------+
```
> NOTE: Our current implementation can create duplicate entries in tables, so it is recommended to use `.dropDuplicates()` when needed. We are working on fixing this.

#### Analysis example

Here, we go through an example of comparing the `ping` latencies across the runs with 2 configurations. We will use the `ping` table you created.

Find the runs you created by the note- for example, the TDD default configuration run had a run ID `b06d540f-ba3d-4b40-8f53-4b4ae3dcf207`.
Use these to see data relevant to a specific run:

```
# PLEASE FILL YOUR RUN IDs BELOW- THEY WILL BE DIFFERENT.
>>> tdd_first_run_id = "<<< FILL IN >>>"
>>> tdd_second_run_id = "<<< FILL IN >>>"
>>> df_run_6dl_3ul = spark.table("demo.default.ping").filter(F.col("run_id") == tdd_first_run_id).withColumn("timestamp", F.to_timestamp("timestamp")).sort("timestamp")
>>> df_run_8dl_1ul = spark.table("demo.default.ping").filter(F.col("run_id") == tdd_second_run_id).withColumn("timestamp", F.to_timestamp("timestamp")).sort("timestamp")
>>> # Parse ping latency using regexp_extract
>>> time_re = r'time=(\d+\.*\d*)\sms'
>>> latency_ms_6dl_3ul = df_run_6dl_3ul.withColumn("latency_ms", F.regexp_extract("payload", time_re, 1).cast("float")).select(["timestamp", "latency_ms"])
>>> latency_ms_8dl_1ul = df_run_8dl_1ul.withColumn("latency_ms", F.regexp_extract("payload", time_re, 1).cast("float")).select(["timestamp", "latency_ms"])
>>> # Now, do an average (across time) of latency for both dataframes to get the average latency for both runs
>>> latency_ms_6dl_3ul.agg(F.avg("latency_ms").alias("average_latency_ms")).show()
+------------------+
|average_latency_ms|
+------------------+
| 32.43411307492916|
+------------------+

>>> latency_ms_8dl_1ul.agg(F.avg("latency_ms").alias("average_latency_ms")).show()
+------------------+
|average_latency_ms|
+------------------+
| 31.33060504872604|
+------------------+
>>> # see max latency instead
>>> latency_ms_6dl_3ul.agg(F.max("latency_ms").alias("median_latency_ms")).show()
+-----------------+
|median_latency_ms|
+-----------------+
|            185.0|
+-----------------+

>>> latency_ms_8dl_1ul.agg(F.max("latency_ms").alias("median_latency_ms")).show()
+-----------------+
|median_latency_ms|
+-----------------+
|             50.1|
+-----------------+
>>> # use SQL expressions inside PySpark to get different percentiles of latency
>>> latency_ms_6dl_3ul.agg(F.expr("percentile_approx(latency_ms, array(0.25, 0.5, 0.75, 0.9, 0.95, 0.99))").alias("quantiles")).show(truncate=False)
+------------------------------------+
|quantiles                           |
+------------------------------------+
|[25.7, 31.1, 36.6, 40.0, 41.2, 76.3]|
+------------------------------------+
>>> latency_ms_8dl_1ul.agg(F.expr("percentile_approx(latency_ms, array(0.25, 0.5, 0.75, 0.9, 0.95, 0.99))").alias("quantiles")).show(truncate=False)
+------------------------------------+
|quantiles                           |
+------------------------------------+
|[25.6, 31.3, 36.6, 39.8, 41.3, 47.2]|
+------------------------------------+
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
