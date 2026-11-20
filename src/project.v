/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_example (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  // All output pins must be assigned. If not used, assign to 0.
  assign uo_out[7:2] = 6'b0;
  assign uio_out = 8'b0;
  assign uio_oe  = 8'b0;

  // Short divider for simulation. Choose a divider for the intended clock and baud.
  uart_tx #(.CYCLES_PER_BIT(4)) transmitter (
      .clk(clk),
      .rst_n(rst_n),
      .start(uio_in[0]),
      .data(ui_in),
      .tx(uo_out[0]),
      .busy(uo_out[1])
  );

  // List all unused inputs to prevent warnings
  wire _unused = &{ena, uio_in[7:1], 1'b0};

endmodule
