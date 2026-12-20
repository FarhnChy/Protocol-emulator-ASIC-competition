// SPDX-License-Identifier: Apache-2.0
`default_nettype none

module sequencer (
    input wire clk,
    input wire rst_n,
    input wire run,
    input wire stop,
    input wire valid,
    input wire [7:0] instruction,
    output reg [4:0] pc,
    output reg running,
    output reg [5:0] pins
);
  reg [5:0] remaining;
  wire [1:0] opcode = instruction[7:6];
  wire [5:0] operand = instruction[5:0];
  localparam [1:0] SET = 2'b00, WAIT_OP = 2'b01, JMP = 2'b10, HALT = 2'b11;
  wire halt_request = !valid || opcode == HALT || (opcode == JMP && operand > 15);

  always @(posedge clk) begin
    if (!rst_n || stop || (running && remaining == 0 && halt_request)) begin
      running   <= 0;
      pins      <= 0;
      pc        <= 0;
      remaining <= 0;
    end else if (!running) begin
      running <= run;
    end else if (remaining != 0) begin
      remaining <= remaining - 1'b1;
    end else begin
      // The fifth PC bit lets fall-through reach invalid address 16 safely.
      pc <= pc + 1'b1;
      case (opcode)
        SET:     pins <= operand;
        WAIT_OP: remaining <= operand; // This edge counts as the first wait clock.
        JMP:     pc <= operand[4:0];
        default: ; // HALT handled above.
      endcase
    end
  end
endmodule
