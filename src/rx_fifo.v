// SPDX-License-Identifier: Apache-2.0
`default_nettype none

module rx_fifo (
    input wire clk, clear, frame_done, frame_ok, pop,
    input wire [7:0] data,
    output wire [7:0] head, status
);
  reg [7:0] words [0:7];
  reg [2:0] rd, wr;
  reg [3:0] count;
  reg previous_pop, overflow, framing_error;
  wire take = pop && !previous_pop && count != 0;
  wire offer = frame_done && frame_ok;
  wire put = offer && (count < 8 || take);
  assign head = count == 0 ? 8'd0 : words[rd];
  assign status = {overflow, framing_error, 2'b00, count};

  always @(posedge clk) begin
    if (clear) begin
      rd <= 0;
      wr <= 0;
      count <= 0;
      overflow <= 0;
      framing_error <= 0;
      previous_pop <= 0;
    end else begin
      previous_pop <= pop;
      if (frame_done && !frame_ok)
        framing_error <= 1;
      if (offer && !put)
        overflow <= 1;
      if (take)
        rd <= rd + 1'b1;
      if (put) begin
        words[wr] <= data;
        wr <= wr + 1'b1;
      end
      if (put && !take)
        count <= count + 1'b1;
      else if (take && !put)
        count <= count - 1'b1;
    end
  end
endmodule
