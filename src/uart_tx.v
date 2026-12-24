// SPDX-License-Identifier: Apache-2.0

`default_nettype none

module uart_tx #(
    parameter integer CYCLES_PER_BIT = 4  // Must be at least 1.
) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       start,
    input  wire [7:0] data,
    output reg        tx,
    output reg        busy
);

  localparam [1:0] IDLE = 2'd0, START_BIT = 2'd1,
                   DATA_BITS = 2'd2, STOP_BIT = 2'd3;
  localparam integer TIMER_WIDTH = (CYCLES_PER_BIT > 1) ? $clog2(CYCLES_PER_BIT) : 1;
  localparam integer LAST_CYCLE = CYCLES_PER_BIT - 1;

  reg [1:0] state;
  reg [TIMER_WIDTH-1:0] bit_timer;
  reg [2:0] bit_index;
  reg [7:0] latched_data;

  always @(posedge clk) begin
    if (!rst_n) begin
      state        <= IDLE;
      bit_timer    <= 0;
      bit_index    <= 0;
      latched_data <= 0;
      tx           <= 1'b1;
      busy         <= 1'b0;
    end else if (state == IDLE) begin
      if (start) begin
        latched_data <= data;
        bit_timer    <= 0;
        bit_index    <= 0;
        tx           <= 1'b0;
        busy         <= 1'b1;
        state        <= START_BIT;
      end
    end else if (bit_timer == LAST_CYCLE[TIMER_WIDTH-1:0]) begin
      // The current bit has occupied a full interval.
      bit_timer <= 0;
      case (state)
        START_BIT: begin
          tx    <= latched_data[0];
          state <= DATA_BITS;
        end
        DATA_BITS: begin
          if (bit_index == 3'd7) begin
            tx    <= 1'b1;
            state <= STOP_BIT;
          end else begin
            bit_index <= bit_index + 3'd1;
            tx        <= latched_data[bit_index + 3'd1];
          end
        end
        STOP_BIT: begin
          busy  <= 1'b0;
          state <= IDLE;
        end
        default: begin
          tx    <= 1'b1;
          busy  <= 1'b0;
          state <= IDLE;
        end
      endcase
    end else begin
      bit_timer <= bit_timer + 1'b1;
    end
  end
endmodule
