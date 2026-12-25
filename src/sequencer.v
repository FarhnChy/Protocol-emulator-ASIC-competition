// SPDX-License-Identifier: Apache-2.0
`default_nettype none

module sequencer (
    input wire clk,
    input wire rst_n,
    input wire run,
    input wire stop,
    input wire sda,
    output reg [1:0] pull_low,
    input wire [12:0] reload,
    input wire valid,
    input wire [7:0] instruction,
    input wire [7:0] inputs,
    output reg [4:0] pc,
    output reg running,
    output reg [5:0] pins,
    output reg [7:0] received,
    output reg [3:0] received_count
);
  reg [5:0] remaining;
  reg [12:0] countdown;
  wire tick = countdown == 0;
  wire [1:0] opcode = instruction[7:6];
  wire [5:0] operand = instruction[5:0];
  localparam [1:0] SET = 2'b00, WAIT_OP = 2'b01, JMP = 2'b10;
  reg sampled;
  reg pulse_rise, pulse_fall;
  reg capture_pending;
  wire shift_input = instruction[7:3] == 5'b11110;
  wire transfer = instruction[7:3] == 5'b11111;
  wire pulse = instruction[7:4] == 4'hd || transfer;
  wire sample_input = instruction[7:3] == 5'b11001;
  wire branch_high = instruction[7:4] == 4'he;
  wire drive = instruction[7:2] == 6'b110001;
  wire bus_bit = instruction[7:2] == 6'b110000 && instruction[1:0] != 0;
  reg [1:0] phase;
  wire read_bit = instruction == 8'hc3 && phase == 3;
  wire halt_request = !valid || instruction == 8'hc0
                      || (opcode == JMP && operand > 15);

  // Keep the last eight samples available after STOP or HALT.
  always @(posedge clk) begin
    if (!rst_n || (!running && run && !stop)) begin
      received <= 0;
      received_count <= 0;
    end else if (running && tick && !stop && remaining == 0 &&
                 (pulse_rise ? capture_pending : (valid && (shift_input || read_bit)))) begin
      received <= {received[6:0], pulse_rise ? inputs[0] :
                  read_bit ? sda : inputs[instruction[2:0]]};
      if (received_count < 8)
        received_count <= received_count + 1'b1;
    end
  end

  always @(posedge clk) begin
    if (!rst_n || stop || (running && tick && !pulse_rise && remaining == 0 && halt_request)) begin
      pulse_rise <= 0;
      phase <= 0;
      pull_low <= 0;
      capture_pending <= 0;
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
          if (drive)
            pull_low <= instruction[1:0];
          else if (bus_bit) begin
            // Keep the current word selected for two low and two high ticks.
            if (phase != 3)
              pc <= pc;
            phase <= phase + 1'b1;
            case (phase)
              0: pull_low[0] <= 1;
              1: pull_low[1] <= instruction == 8'hc1;
              2: pull_low[0] <= 0;
              3: pull_low <= pull_low;
            endcase
          end else if (pulse) begin
            pins <= {1'b0, !transfer && instruction[3], instruction[2:0], 1'b0};
            capture_pending <= transfer;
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
