// SPDX-License-Identifier: Apache-2.0
`default_nettype none

module sequencer (
    input wire clk,
    input wire rst_n,
    input wire run,
    input wire stop,
    input wire [12:0] reload,
    input wire valid,
    input wire [7:0] instruction,
    input wire [7:0] inputs,
    output reg [4:0] pc,
    output reg running,
    output reg [5:0] pins
);
  reg [5:0] remaining;
  reg [12:0] countdown;
  wire tick = countdown == 0;
  wire [1:0] opcode = instruction[7:6];
  wire [5:0] operand = instruction[5:0];
  localparam [1:0] SET = 2'b00, WAIT_OP = 2'b01, JMP = 2'b10, HALT = 2'b11;
  reg sampled;
  reg pulse_rise, pulse_fall;
  wire pulse = instruction[7:4] == 4'hd;
  wire sample_input = instruction[7:3] == 5'b11001;
  wire branch_high = instruction[7:4] == 4'he;
  wire halt_request = !valid || (opcode == HALT && !sample_input && !branch_high && !pulse)
                      || (opcode == JMP && operand > 15);

  always @(posedge clk) begin
    if (!rst_n || stop || (running && tick && !pulse_rise && remaining == 0 && halt_request)) begin
      pulse_rise <= 0;
      pulse_fall <= 0;
      countdown <= 0;
      running   <= 0;
      pins      <= 0;
      pc        <= 0;
      remaining <= 0;
      sampled   <= 0;
    end else if (!running) begin
      running <= run;
    end else if (!tick) begin
      countdown <= countdown - 1'b1;
    end else if (pulse_rise) begin
      // Finish the current instruction before decoding the next word.
      countdown <= reload;
      pins[0] <= 1;
      pulse_rise <= 0;
      pulse_fall <= 1;
    end else if (remaining != 0) begin
      countdown <= reload;
      remaining <= remaining - 1'b1;
    end else begin
      countdown <= reload;
      // SET or another PULSE can replace the whole bus on this edge.
      if (pulse_fall)
        pins[0] <= 0;
      pulse_fall <= 0;
      // The fifth PC bit lets fall-through reach invalid address 16 safely.
      pc <= pc + 1'b1;
      case (opcode)
        SET:     pins <= operand;
        WAIT_OP: remaining <= operand; // This edge counts as the first wait tick.
        JMP:     pc <= operand[4:0];
        default: begin
          if (pulse) begin
            pins <= {1'b0, instruction[3:0], 1'b0};
            pulse_rise <= 1;
          end else if (sample_input)
            sampled <= inputs[instruction[2:0]];
          else if (branch_high && sampled)
            pc <= {1'b0, instruction[3:0]};
        end
      endcase
    end
  end
endmodule
