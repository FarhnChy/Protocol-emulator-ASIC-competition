/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_farhnchy_protocol_emulator (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  wire tx, busy;
  wire [7:0] read_data;
  wire running, read_valid;
  wire [4:0] pc;
  wire [5:0] pins;
  wire [7:0] received;
  wire [3:0] received_count;
  wire last_sample;
  // UIO[5:4] double as SDA/SCL. Ignore bus levels during STOP and readback.
  wire [7:0] host_command = uio_in & 8'hcf;
  wire read_capture = rst_n && !busy && !running &&
                      (host_command == 8'h08 || host_command == 8'h0a || host_command == 8'h0c);
  wire programming = uio_in[7] && !busy && !running && rst_n;
  wire stream = uio_in == 8'h0e;
  wire arm_rx = uio_in == 8'h06 || stream;
  wire run_command = uio_in == 8'h02 || uio_in == 8'h32 || arm_rx;
  wire stop = host_command == 8'h04;
  wire [1:0] pull_low;
  reg bus_enabled, previous_run;
  wire launch = run_command && !previous_run && !busy && !running && !stop;
  wire frame_done, frame_ok;
  wire [7:0] fifo_head, fifo_status;
  wire streaming;
  wire fifo_access = rst_n && !busy && (!running || streaming);
  rx_fifo queue (
      .clk(clk), .clear(!rst_n || launch),
      .frame_done(frame_done), .frame_ok(frame_ok), .data(received),
      .pop(fifo_access && uio_in == 8'h1c),
      .head(fifo_head), .status(fifo_status)
  );
  always @(posedge clk)
    if (!rst_n || stop)
      bus_enabled <= 0;
    else if (launch)
      bus_enabled <= uio_in[5];
  // Idle command 01hhhhh0 and ui_in carry a 13-bit tick period minus one.
  reg [12:0] reload;
  always @(posedge clk) begin
    if (!rst_n)
      reload <= 13'd0;
    else if (!busy && !running && uio_in[7:6] == 2'b01 && !uio_in[0])
      reload <= {uio_in[5:1], ui_in};
  end

  always @(posedge clk)
    previous_run <= rst_n && run_command;

  // Finish any UART frame before sharing the dedicated outputs with the host.
  assign uo_out = programming ? read_data :
                  fifo_access && uio_in == 8'h18 ? fifo_status :
                  fifo_access && uio_in == 8'h1a ? fifo_head :
                  read_capture && uio_in[2] ? {7'b0, last_sample} :
                  read_capture ? (uio_in[1] ? {4'b0, received_count} : received) :
                  {pins, busy || running, tx};
  assign uio_out = 8'b0;
  assign uio_oe  = {2'b0, bus_enabled ? pull_low : 2'b0, 4'b0};

  // Short divider for simulation. Choose a divider for the intended clock and baud.
  uart_tx #(.CYCLES_PER_BIT(4)) transmitter (
      .clk(clk),
      .rst_n(rst_n),
      .start(uio_in[0] && !uio_in[7] && !running),
      .data(ui_in),
      .tx(tx),
      .busy(busy)
  );

  program_store store (
      .clk(clk),
      .rst_n(rst_n),
      .write_en(programming && uio_in[6]),
      .address(running ? pc : uio_in[5:1]),
      .write_data(ui_in),
      .read_data(read_data),
      .read_valid(read_valid)
  );

  sequencer engine (
      .reload(reload),
      .clk(clk),
      .rst_n(rst_n),
      .run(launch),
      .stream(stream),
      .streaming(streaming),
      .frame_done(frame_done),
      .frame_ok(frame_ok),
      .arm_rx(arm_rx),
      .last_sample(last_sample),
      .stop(stop),
      .sda(uio_in[5]),
      .bus_enabled(bus_enabled),
      .pull_low(pull_low),
      .valid(read_valid),
      .instruction(read_data),
      .inputs(ui_in),
      .pc(pc),
      .running(running),
      .pins(pins),
      .received(received),
      .received_count(received_count)
  );

  // List all unused inputs to prevent warnings
  wire _unused = &{ena, 1'b0};

endmodule
